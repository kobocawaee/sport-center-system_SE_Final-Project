import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, parseApiError } from "../../shared/errors";
import {
  createCourse, updateCourse, type CoachOut, type CourseOut, type CourseUpdate, type VenueOut,
} from "./courseApi";
import {
  COURSE_FIELD_ORDER, conflictSessions, mapCourseServerError, validateCourse,
  type ConflictSession, type CourseErrors, type CourseField, type CourseValues, type FieldError,
} from "./courseRules";

type Props = {
  mode: "create" | "edit";
  course?: CourseOut; // edit 時必填
  coaches: CoachOut[]; // 啟用中教練
  classrooms: VenueOut[]; // 課程制場地
  onDone: (saved: CourseOut) => void;
  onFailed: () => void;
  onUnauthenticated: () => void;
  onCancel: () => void;
};

const FIELD_ID: Record<CourseField, string> = {
  name: "course-name", coach_id: "course-coach", classroom_id: "course-classroom",
  seat_limit: "course-seat-limit", price: "course-price", description: "course-description",
};

function ErrorLine({ id, e }: { id: string; e?: FieldError }) {
  if (!e) return null;
  return (
    <p id={id} className="m-0 text-destructive">
      <strong>{e.message}</strong>
      {e.hint && <span className="block text-[13px] font-normal text-muted-foreground">{e.hint}</span>}
    </p>
  );
}

/** 新增／編輯課程。改教練或教室造成場次衝突（409）時，在表單上方列出衝突場次，課程維持原狀。 */
// 說明的空字串與 null 視為相同（舊資料可能存成空字串）
const norm = (x: unknown) => (x === "" ? null : x);

export default function CourseForm({ mode, course, coaches, classrooms, onDone, onFailed, onCancel, onUnauthenticated }: Props) {
  const [v, setV] = useState<CourseValues>({
    name: course?.name ?? "", coach_id: course ? String(course.coach_id) : "", classroom_id: course ? String(course.classroom_id) : "",
    seat_limit: course ? String(course.seat_limit) : "", price: course ? String(course.price) : "",
    description: course?.description ?? "",
  });
  const [errors, setErrors] = useState<CourseErrors>({});
  const [formError, setFormError] = useState<FieldError | null>(null);
  const [conflicts, setConflicts] = useState<ConflictSession[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const formErrorRef = useRef<HTMLParagraphElement>(null);

  const set = (k: CourseField, value: string) => setV((p) => ({ ...p, [k]: value }));
  // 編輯時若原教練（已停用）或原教室（已改非課程制）不在下拉清單，仍保留為選項，避免下拉空白
  const coachOptions =
    course && !coaches.some((x) => x.id === course.coach_id) ? [...coaches, { id: course.coach_id, name: course.coach_name }] : coaches;
  const roomOptions =
    course && !classrooms.some((x) => x.id === course.classroom_id)
      ? [...classrooms, { id: course.classroom_id, name: course.classroom_name } as VenueOut]
      : classrooms;

  function focusFirst(errs: CourseErrors) {
    const first = COURSE_FIELD_ORDER.find((f) => errs[f]);
    if (first) setTimeout(() => document.getElementById(FIELD_ID[first])?.focus(), 0);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setConflicts([]);
    const errs = validateCourse(v);
    setErrors(errs);
    if (Object.keys(errs).length > 0) return focusFirst(errs);
    const next = {
      name: v.name.trim(), coach_id: Number(v.coach_id), classroom_id: Number(v.classroom_id),
      seat_limit: Number(v.seat_limit), price: Number(v.price), description: v.description.trim() || null,
    };
    setSubmitting(true);
    try {
      let saved: CourseOut;
      if (mode === "create") {
        const { description, ...rest } = next;
        saved = await createCourse(description === null ? rest : { ...rest, description });
      } else {
        const body: CourseUpdate = {};
        (Object.keys(next) as (keyof typeof next)[]).forEach((k) => {
          if (norm(next[k]) !== norm(course![k])) (body as Record<string, unknown>)[k] = next[k];
        });
        if (Object.keys(body).length === 0) return onCancel(); // 沒有變更
        saved = await updateCourse(course!.id, body);
      }
      onDone(saved);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") return onUnauthenticated();
      const { form, ...fieldErrs } = mapCourseServerError(apiErr);
      setErrors(fieldErrs);
      setFormError(form ?? null);
      setConflicts(apiErr.code === "COURSE_SCHEDULE_CONFLICT" ? conflictSessions(apiErr) : []);
      if (form) setTimeout(() => formErrorRef.current?.focus(), 0);
      else focusFirst(fieldErrs);
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  const invalid = (f: CourseField) => (errors[f] ? "true" : undefined);
  const described = (f: CourseField) => (errors[f] ? `${FIELD_ID[f]}-error` : undefined);

  return (
    <form
      onSubmit={submit}
      noValidate
      aria-label={mode === "create" ? "新增課程" : "編輯課程"}
      className="mb-4 rounded-md border border-border bg-white p-4"
    >
      <h2 className="m-0 mb-3 text-base font-bold">{mode === "create" ? "新增課程" : `編輯課程：${course!.name}`}</h2>
      {formError && (
        <div className="mb-3">
          <p ref={formErrorRef} role="alert" tabIndex={-1} className="m-0 text-destructive outline-none">
            <strong>{formError.message}</strong>
            {formError.hint && <span className="block text-[13px] font-normal text-muted-foreground">{formError.hint}</span>}
          </p>
          {conflicts.length > 0 && (
            <ul aria-label="衝突場次" className="m-0 mt-2 list-disc pl-5 text-sm">
              {conflicts.map((s) => (
                <li key={`${s.id}-${s.reason}`}>
                  {s.start}{s.end && `–${s.end}`}　{s.course_name}（{s.reason === "coach" ? "教練" : "教室"}衝突）
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.name}>課程名稱</Label>
          <Input id={FIELD_ID.name} value={v.name} autoComplete="off" onChange={(e) => set("name", e.target.value)} aria-invalid={invalid("name")} aria-describedby={described("name")} />
          <ErrorLine id="course-name-error" e={errors.name} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.coach_id}>教練</Label>
          <Select value={v.coach_id} onValueChange={(val) => set("coach_id", val)}>
            <SelectTrigger id={FIELD_ID.coach_id} className="w-full" aria-invalid={invalid("coach_id")} aria-describedby={described("coach_id")}>
              <SelectValue placeholder="請選擇教練" />
            </SelectTrigger>
            <SelectContent>
              {coachOptions.map((x) => (
                <SelectItem key={x.id} value={String(x.id)}>{x.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="course-coach-error" e={errors.coach_id} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.classroom_id}>教室</Label>
          <Select value={v.classroom_id} onValueChange={(val) => set("classroom_id", val)}>
            <SelectTrigger id={FIELD_ID.classroom_id} className="w-full" aria-invalid={invalid("classroom_id")} aria-describedby={described("classroom_id")}>
              <SelectValue placeholder="請選擇教室" />
            </SelectTrigger>
            <SelectContent>
              {roomOptions.map((x) => (
                <SelectItem key={x.id} value={String(x.id)}>{x.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="course-classroom-error" e={errors.classroom_id} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.seat_limit}>名額</Label>
          <Input id={FIELD_ID.seat_limit} inputMode="numeric" value={v.seat_limit} autoComplete="off" onChange={(e) => set("seat_limit", e.target.value)} aria-invalid={invalid("seat_limit")} aria-describedby={described("seat_limit")} />
          <ErrorLine id="course-seat-limit-error" e={errors.seat_limit} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.price}>價格（元）</Label>
          <Input id={FIELD_ID.price} inputMode="numeric" value={v.price} autoComplete="off" onChange={(e) => set("price", e.target.value)} aria-invalid={invalid("price")} aria-describedby={described("price")} />
          <ErrorLine id="course-price-error" e={errors.price} />
        </div>
        <div className="grid content-start gap-1 sm:col-span-2">
          <Label htmlFor={FIELD_ID.description}>說明（選填）</Label>
          <Textarea id={FIELD_ID.description} value={v.description} onChange={(e) => set("description", e.target.value)} aria-invalid={invalid("description")} aria-describedby={described("description")} />
          <ErrorLine id="course-description-error" e={errors.description} />
        </div>
      </div>
      <div className="mt-4 flex gap-2">
        <Button type="submit" disabled={submitting}>{submitting ? "處理中…" : mode === "create" ? "新增" : "儲存"}</Button>
        <Button type="button" variant="outline" onClick={onCancel}>返回</Button>
      </div>
    </form>
  );
}
