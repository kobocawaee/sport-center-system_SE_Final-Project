import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatDateTime, METHOD_LABELS, PAGE_SIZE, SOURCE_LABELS, TYPE_LABELS, type PaymentItem, type PaymentList } from "./paymentsApi";

const SourceHead = () => <TableHead scope="col">來源</TableHead>;
const TypeHead = () => <TableHead scope="col">類型</TableHead>;
const sourceCell = (p: PaymentItem) => (
  <TableCell>
    {SOURCE_LABELS[p.source_type]} #{p.source_id}
  </TableCell>
);
const typeCell = (p: PaymentItem) => <TableCell>{TYPE_LABELS[p.type]}</TableCell>;

/** 付款紀錄表格（唯讀）。員工版多「會員」與「經手員工」欄；經手員工無則空白。 */
export function PaymentsTable({ data, staffView, caption }: { data: PaymentList; staffView: boolean; caption: string }) {
  return (
    <Table>
      <caption className="sr-only">{caption}</caption>
      <TableHeader>
        <TableRow>
          <TableHead scope="col">時間</TableHead>
          {staffView && <TableHead scope="col">會員</TableHead>}
          {/* 欄序依規格：會員版「類型、來源」，員工版「來源、類型」 */}
          {staffView ? <SourceHead /> : <TypeHead />}
          {staffView ? <TypeHead /> : <SourceHead />}
          <TableHead scope="col" className="text-right">金額</TableHead>
          <TableHead scope="col">方式</TableHead>
          {staffView && <TableHead scope="col">經手員工</TableHead>}
        </TableRow>
      </TableHeader>
      <TableBody>
        {data.items.map((p) => (
          <TableRow key={p.id}>
            <TableCell>
              <time dateTime={p.created_at}>{formatDateTime(p.created_at)}</time>
            </TableCell>
            {staffView && (
              <TableCell>
                {p.member_name}（{p.member_no}）
              </TableCell>
            )}
            {staffView ? sourceCell(p) : typeCell(p)}
            {staffView ? typeCell(p) : sourceCell(p)}
            <TableCell className="text-right tabular-nums">NT$ {p.amount.toLocaleString("en-US")}</TableCell>
            <TableCell>{METHOD_LABELS[p.method]}</TableCell>
            {staffView && <TableCell>{p.staff_name ?? ""}</TableCell>}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

/** 分頁列：共 N 筆、第 a–b 筆、上一頁／下一頁（不用無限捲動）。 */
export function Pager({ data, onOffset }: { data: PaymentList; onOffset: (offset: number) => void }) {
  const from = data.total === 0 ? 0 : data.offset + 1;
  const to = Math.min(data.offset + data.items.length, data.total);
  return (
    <nav aria-label="分頁" className="flex flex-wrap items-center gap-3">
      <span>
        共 {data.total} 筆，第 {from}–{to} 筆
      </span>
      <Button type="button" variant="outline" disabled={data.offset <= 0} onClick={() => onOffset(Math.max(0, data.offset - PAGE_SIZE))}>
        上一頁
      </Button>
      <Button type="button" variant="outline" disabled={data.offset + data.items.length >= data.total} onClick={() => onOffset(data.offset + PAGE_SIZE)}>
        下一頁
      </Button>
    </nav>
  );
}
