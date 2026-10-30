# backend/performance_tests/locustfile.py
"""
壓力測試配置：80/20 流量分配模式
==================================

總體架構：
- DoctorUser (weight=1)：1 個醫生
- PatientUser (weight=4)：4 個患者
比例約為 1:4

流量分配：
- 掛號 (book_tomorrow, @task(8))：約 80% 全局流量
  * 患者任務權重 8 / (8+2) = 80%
  * 患者占全局 4/(1+4) = 80%
  * 總流量 = 80% * 80% ≈ 64% 全局流量

- 報到 (checkin_today, @task(2))：約 16% 全局流量
  * 患者任務權重 2 / (8+2) = 20%
  * 患者占全局 4/(1+4) = 80%
  * 總流量 = 20% * 80% ≈ 16% 全局流量

- 叫號 (call_next, @task(5))：約 5% 全局流量
  * 醫生任務權重 5 / (5+5) = 50%
  * 醫生占全局 1/(1+4) = 20%
  * 總流量 = 50% * 20% ≈ 10% 全局流量

- 寫病歷 (write_record, @task(5))：約 5% 全局流量
  * 醫生任務權重 5 / (5+5) = 50%
  * 醫生占全局 1/(1+4) = 20%
  * 總流量 = 50% * 20% ≈ 10% 全局流量

最重點 = 掛號（80%）占絕對優勢，確保測試掛號是否能承受高併發
"""

import random
from locust import HttpUser, task, between
from datetime import datetime, timedelta
from faker import Faker

# --- 設定 ---
fake = Faker('zh_TW')
today_str = datetime.now().strftime("%Y-%m-%d")
tomorrow_str = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

class DoctorUser(HttpUser):
    """
    醫生角色：負責「今天」的戰場 (叫號、寫病歷) - 占總負載 20%
    權重 = 1，確保醫生數量相對少（掛號患者是醫生的 4 倍）
    """
    weight = 1
    wait_time = between(40, 50) # 醫生動作稍微慢一點

    def on_start(self):
        """醫生登入，並智慧選擇班表開診"""
        self.user_email = "doctor" # 請確認這是你 DB 裡的醫生帳號
        self.user_password = "123123"
        self.schedule_id = None
        self.token = None

        # 1. 登入
        with self.client.post("/api/v1/auth/token", data={"username": self.user_email, "password": self.user_password}, catch_response=True) as response:
            if response.status_code == 200:
                self.token = response.json().get('access_token')
                self.client.headers["Authorization"] = f"Bearer {self.token}"
            else:
                response.failure(f"Doctor login failed: {response.status_code}")
                return

        # 2. 獲取今天的班表並智慧選擇
        with self.client.get(f"/api/v1/doctor/schedules?date_str={today_str}", name="/doctor/schedules?date=today", catch_response=True) as response:
            if not response.ok or not response.json():
                print("[Doctor] No schedule for today. Doctor will be idle.")
                return

            all_schedules = response.json()
            potential_schedules = []

            # 遍歷所有班表，查詢候診人數
            for schedule_info in all_schedules:
                current_schedule_id = schedule_info.get("id") or schedule_info.get("schedule_id")
                if not current_schedule_id:
                    continue

                with self.client.get(f"/api/v1/doctor/schedules/{current_schedule_id}/queue-status", name=f"/doctor/schedules/{current_schedule_id}/queue-status", catch_response=True) as queue_response:
                    if queue_response.ok and queue_response.json():
                        waiting_count = queue_response.json().get("waiting_count", 0)
                        if waiting_count > 0:
                            potential_schedules.append((current_schedule_id, waiting_count))
            
            # 優先選擇有候診病患的班表
            if potential_schedules:
                # 簡單地選擇一個有候診病患的班表
                self.schedule_id = random.choice(potential_schedules)[0]
                print(f"[Doctor] Selected active schedule (waiting patients > 0): {self.schedule_id}")
            elif all_schedules: # 如果沒有有人的班表，就隨機選一個
                self.schedule_id = random.choice(all_schedules).get("id") or random.choice(all_schedules).get("schedule_id")
                print(f"[Doctor] Selected random schedule (no waiting patients): {self.schedule_id}")
            else:
                print("[Doctor] No schedules available for today after checking queue status.")
                return # 無班表可選，醫生將閒置

        # 3. 開診 (Open Clinic)
        if self.schedule_id:
            with self.client.post(f"/api/v1/doctor/schedules/{self.schedule_id}/open-clinic", name="/doctor/schedules/{id}/open-clinic", catch_response=True) as response:
                if response.status_code in [200, 400]: # 400 可能代表已經開診過了，視為成功
                    response.success()
                    print(f"[Doctor] Opened clinic for schedule: {self.schedule_id}")
                else:
                    response.failure(f"Failed to open clinic for schedule {self.schedule_id}: {response.text}")

    @task(5)  # 權重調整為 5（總共 10，約 50/50 分配給叫號和寫病歷）
    def call_next(self):
        """任務 A: 叫號 (20% 總負載的 50% = 10%)"""
        if not self.schedule_id: 
            return # 沒有選定班表，不執行叫號

        with self.client.post(f"/api/v1/doctor/schedules/{self.schedule_id}/call-next-patient", name="/doctor/schedules/{id}/call-next-patient", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
                print(f"[Doctor] Call success for schedule: {self.schedule_id}!")
            elif response.status_code == 404: # 404 代表沒人排隊
                response.success() # 視為正常情況
                print(f"[Doctor] No patient to call in schedule {self.schedule_id}.")
            elif response.status_code != 200:
                response.failure(f"Call next failed: {response.text}")

    @task(5)  # 權重調整為 5（總共 10，約 50/50 分配給叫號和寫病歷）
    def write_record(self):
        """任務 B: 寫病歷 (寫入大量資料) - 簡化版本"""
        if not self.schedule_id: 
            return # 沒有選定班表，不執行寫病歷

        # 嘗試從 waiting-patients 獲取候診患者（最可靠的來源）
        target_patient_id = None
        with self.client.get(f"/api/v1/doctor/schedules/{self.schedule_id}/waiting-patients", name="/doctor/schedules/{id}/waiting-patients", catch_response=True) as response:
            if response.ok and response.json():
                patients = response.json()
                if patients:
                    target_patient_id = patients[0].get("patient_id")
                    print(f"[Doctor Write] Found waiting patient: {target_patient_id}")
        
        # 如果沒有候診患者，就跳過寫病歷（壓力測試的正常情況）
        if not target_patient_id:
            print(f"[Doctor Write] No waiting patients for schedule {self.schedule_id}, skipping...")
            return
        
        # 構建病歷 payload（只包含 schema 接受的字段）
        payload = {
            "patient_id": target_patient_id,
            "summary": fake.text(max_nb_chars=200),
            "prescription": fake.text(max_nb_chars=500)
        }
        
        with self.client.post("/api/v1/medical-records/", json=payload, name="/medical-records/", catch_response=True) as response:
            if response.status_code == 201:
                response.success()
                print(f"[Doctor Write] ✓ Successfully created medical record for patient {target_patient_id}")
            elif response.status_code == 200:
                response.success()
                print(f"[Doctor Write] ✓ Successfully updated medical record for patient {target_patient_id}")
            elif response.status_code == 409:
                response.success() # 409 = 重複，視為成功
                print(f"[Doctor Write] Status 409 (normal - duplicate record)")
            else:
                # 其他錯誤才視為失敗
                print(f"[Doctor Write] ✗ Write failed: {response.status_code} - {response.text[:200]}")
                response.failure(f"Write record failed: {response.status_code}")


class PatientUser(HttpUser):
    """
    病患角色：主要進行掛號（80% 總負載）與輔助流程（20% 總負載）
    weight = 4：確保掛號用戶是醫生的 4 倍
    - @task(8)：掛號任務，占 80% 的病患負載 = 約 64% 的全局負載
    - @task(2)：報到任務，占 20% 的病患負載 = 約 16% 的全局負載
    """
    weight = 4  # 掛號患者數量是醫生的 4 倍，確保掛號為主要負載
    wait_time = between(30, 40)

    def on_start(self):
        """病患登入"""
        self.user_email = "test_patient@example.com"
        self.user_password = "123123"
        self.token = None

        with self.client.post("/api/v1/auth/token", data={"username": self.user_email, "password": self.user_password}, catch_response=True) as response:
            if response.status_code == 200:
                self.token = response.json().get('access_token')
                self.client.headers["Authorization"] = f"Bearer {self.token}"

    @task(8)  # 占 80% 的病患任務流量（約 64% 全局流量）
    def book_appointment(self):
        """
        主要任務：掛號班表
        同時掛號今天和明天，確保有足夠的預約讓患者今天報到和醫生寫病歷
        """
        # 隨機選擇掛號今天或明天
        target_date = today_str if random.random() < 0.5 else tomorrow_str
        
        # 1. 查班表
        with self.client.get(f"/api/v1/patient/schedules?date={target_date}", catch_response=True) as response:
            if not response.ok or not response.json(): 
                return
            schedules = response.json()

        if not schedules: 
            return
        target_schedule = random.choice(schedules)
        
        # === 根據 AppointmentCreate Schema 建構 Payload ===
        payload = {
            "doctor_id": target_schedule.get("doctor_id"),
            "date": target_schedule.get("date"), # Pydantic 會自動處理 ISO 格式的日期字串
            "time_period": target_schedule.get("time_period")
        }
        
        print(f"[Patient Book] Booking appointment for {target_date}, doctor_id: {target_schedule.get('doctor_id')}")
        with self.client.post("/api/v1/patient/appointments", json=payload, catch_response=True) as response:
            if response.status_code in [201, 200]:
                response.success()
                print(f"[Patient Book] ✓ Successfully booked appointment for {target_date}")
            elif response.status_code == 409:
                # 409 Conflict 代表額滿或重複掛號，這算測試成功 (後端有擋住)
                response.success()
                print(f"[Patient Book] Status 409 (normal - fully booked or duplicate)")
            elif response.status_code == 422:
                 # 如果還是 422，印出來除錯
                print(f"[Patient Book] ✗ Validation Error (422): {payload}, Response: {response.text}")
                response.failure("Validation Error (422)")
            else:
                print(f"[Patient Book] ✗ Failed: {response.status_code}")
                response.failure(f"Booking failed: {response.status_code}")

    @task(3)  # 改為 3，提高報到頻率（task weight: 8+3=11，報到占 27%，掛號占 73%）
    def checkin_today(self):
        """
        輔助任務：線上報到
        前提：要先有今天的掛號（否則無法報到）
        這個任務測試報到和病患流程的穩定性
        提高頻率以確保有足夠的報到患者讓醫生寫病歷
        """
        # 1. 查自己今天的預約
        # 注意參數名稱：有些後端是 date, 有些是 start_date/end_date，請依你 Swagger 為準
        # 這裡假設用 date=today_str
        with self.client.get(f"/api/v1/patient/appointments?date={today_str}", catch_response=True) as response:
            if not response.ok or not response.json(): 
                return
            my_appts = response.json()

        # 找出狀態是可以報到的 (例如 scheduled)
        # 這裡做個寬鬆判斷，只要有 ID 就試著報到
        if not my_appts: 
            return
            
        target = random.choice(my_appts)
        appt_id = target.get("id") or target.get("appointment_id")

        if not appt_id: 
            return

        # 2. 報到
        print(f"[Patient CheckIn] Attempting to check in for appointment {appt_id}")
        with self.client.post(f"/api/v1/checkin/{appt_id}", catch_response=True) as response:
            if response.status_code in [200, 201]:
                response.success()
                print(f"[Patient CheckIn] ✓ Successfully checked in for appointment {appt_id}")
            elif response.status_code in [400, 409]:
                # 400: 醫生未開診 / 409: 已報到過 -> 這些都算正常流量
                response.success()
                print(f"[Patient CheckIn] Status {response.status_code} (normal): {response.text[:100]}")
            else:
                print(f"[Patient CheckIn] ✗ Failed: {response.status_code}")
                response.failure(f"Check-in failed: {response.status_code}")