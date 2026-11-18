"use client"

import * as React from "react"
import { cn } from "@/lib/utils"
import { Toast as ToastPrimitive } from "radix-ui"

/** 資訊型 Toast 預設約 6 秒消失（EXPERIENCE.md Component Patterns）；滑鼠移入或焦點進入 Viewport 時 Radix 會暫停計時。 */
const TOAST_DURATION_MS = 6000

function ToastProvider({ duration = TOAST_DURATION_MS, ...props }: React.ComponentProps<typeof ToastPrimitive.Provider>) {
  return <ToastPrimitive.Provider duration={duration} {...props} />
}

/** 容器常駐在 DOM（不用 display:none），桌面置於底部置中，手機（<640px）距底 ≥80px 以免被底部分頁蓋住。 */
function ToastViewport({ className, label = "通知（{hotkey}）", ...props }: React.ComponentProps<typeof ToastPrimitive.Viewport>) {
  return (
    <ToastPrimitive.Viewport
      label={label}
      data-slot="toast-viewport"
      className={cn(
        "pointer-events-none fixed inset-x-0 bottom-24 z-50 m-0 flex list-none justify-center p-0 px-4 outline-none sm:bottom-6",
        className,
      )}
      {...props}
    />
  )
}

/** 資訊型：白底＋ink 字＋border-input 邊線，內無可聚焦元素；`type="background"` 讓 Radix 以 polite 播報（foreground 會變 assertive）。 */
function Toast({ className, ...props }: React.ComponentProps<typeof ToastPrimitive.Root>) {
  return (
    <ToastPrimitive.Root
      data-slot="toast"
      type="background"
      className={cn(
        "pointer-events-auto rounded-lg border border-input bg-white p-3 text-sm text-foreground shadow-md",
        className,
      )}
      {...props}
    />
  )
}

function ToastDescription({ className, ...props }: React.ComponentProps<typeof ToastPrimitive.Description>) {
  return <ToastPrimitive.Description data-slot="toast-description" className={cn("m-0", className)} {...props} />
}

export { Toast, ToastDescription, ToastProvider, ToastViewport, TOAST_DURATION_MS }
