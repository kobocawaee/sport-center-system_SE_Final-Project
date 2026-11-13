import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

// 狀態徽章（DESIGN.md badge-*）：膠囊形，底色／文字色成對，兩端相同；文字本身表達狀態，不只靠顏色。
const badgeVariants = cva(
  "inline-flex items-center rounded-full px-2.5 py-0.5 text-sm font-medium whitespace-nowrap",
  {
    variants: {
      variant: {
        success: "bg-success-tint text-success-on-tint",
        warning: "bg-warning-tint text-warning-on-tint",
        danger: "bg-danger-tint text-danger-on-tint",
        info: "bg-info-tint text-info-on-tint",
        neutral: "bg-neutral-tint text-neutral-on-tint",
      },
    },
    defaultVariants: { variant: "neutral" },
  }
)

function Badge({ className, variant, ...props }: React.ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return <span data-slot="badge" className={cn(badgeVariants({ variant }), className)} {...props} />
}

export { Badge, badgeVariants }
