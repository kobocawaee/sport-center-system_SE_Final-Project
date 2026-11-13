import { ChevronsUpDownIcon } from "lucide-react";
import { useState } from "react";
import { Command, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";
import { findExistingType, normalizeVenueType } from "./venueRules";

type Props = {
  id: string;
  value: string; // 目前選定的類型（已正規化或空字串）
  options: string[]; // 既有類型（由場地清單去重）
  onChange: (value: string) => void;
  invalid?: boolean;
  describedBy?: string;
};

/**
 * 場地類型 combobox（EXPERIENCE.md：可選既有或輸入新類型）。
 * 輸入的文字先經 NFKC＋trim 正規化再比對／選用，故「羽球場 」與全形「羽球場」會對到同一個既有類型；
 * 沒有相符的既有類型時，提供「新增『xxx』」選項。
 */
export default function VenueTypeCombobox({ id, value, options, onChange, invalid, describedBy }: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const typed = normalizeVenueType(query);
  const shown = options.filter((o) => o.toLowerCase().includes(typed.toLowerCase()));
  const exact = findExistingType(options, typed) !== undefined; // 不分大小寫，與後端一致

  function pick(v: string) {
    onChange(v);
    setOpen(false);
    setQuery("");
  }

  return (
    <Popover open={open} onOpenChange={(o) => { setOpen(o); if (!o) setQuery(""); }}>
      <PopoverTrigger asChild>
        <button
          type="button"
          id={id}
          role="combobox"
          aria-expanded={open}
          aria-haspopup="listbox"
          aria-invalid={invalid ? "true" : undefined}
          aria-describedby={describedBy}
          className={cn(
            "flex h-9 w-full items-center justify-between gap-2 rounded-md border border-input bg-white px-3 py-2 text-sm shadow-xs outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-ring aria-invalid:border-destructive",
            !value && "text-muted-foreground",
          )}
        >
          <span className="truncate">{value || "選擇既有類型，或輸入新類型"}</span>
          <ChevronsUpDownIcon className="size-4 shrink-0 opacity-50" aria-hidden="true" />
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-(--radix-popover-trigger-width) min-w-56">
        <Command shouldFilter={false}>
          <CommandInput value={query} onValueChange={setQuery} placeholder="搜尋或輸入新類型" aria-label="場地類型" />
          <CommandList>
            {shown.length > 0 && (
              <CommandGroup heading="既有類型">
                {shown.map((o) => (
                  <CommandItem key={o} value={o} onSelect={() => pick(o)}>
                    {o}
                  </CommandItem>
                ))}
              </CommandGroup>
            )}
            {typed && !exact && (
              <CommandGroup>
                <CommandItem value={`__new__${typed}`} onSelect={() => pick(typed)}>
                  新增「{typed}」
                </CommandItem>
              </CommandGroup>
            )}
            {!typed && shown.length === 0 && <p className="m-0 py-4 text-center text-sm text-muted-foreground">尚無既有類型，請輸入新類型</p>}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
