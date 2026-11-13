import * as React from "react"
import { cn } from "@/lib/utils"

// 預設為員工端卡片（白底、border、md 圓角、padding 16）；會員主題下為 xl 圓角、padding 24、輕陰影（DESIGN.md card-member）。
function Card({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card"
      className={cn(
        "flex flex-col gap-3 overflow-hidden rounded-md border bg-card p-4 text-card-foreground [overflow-wrap:anywhere] member:rounded-xl member:p-6 member:shadow-[0_1px_2px_rgba(15,23,42,0.06)]",
        className
      )}
      {...props}
    />
  )
}

function CardTitle({ className, ...props }: React.ComponentProps<"h2">) {
  return <h2 data-slot="card-title" className={cn("m-0 text-xl leading-snug font-bold", className)} {...props} />
}

function CardDescription({ className, ...props }: React.ComponentProps<"p">) {
  return <p data-slot="card-description" className={cn("m-0 text-sm text-muted-foreground", className)} {...props} />
}

export { Card, CardTitle, CardDescription }
