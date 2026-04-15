import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { ListTable } from "@/components/list-table";
import type { TableColumn } from "@/components/list-table";
import { FormModal, FormSection, FormColumns } from "@/components/form-modal";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Plus, Pencil, Trash2 } from "lucide-react";
import {
  useIncidentStatuses,
  useCreateIncidentStatus,
  useUpdateIncidentStatus,
  useDeleteIncidentStatus,
} from "@/hooks/use-incidents";
import type { Geek_incidentstatuses } from "@/generated/models/Geek_incidentstatusesModel";
import { toast } from "sonner";

type StatusRow = Geek_incidentstatuses & Record<string, unknown>;

const COLOR_OPTIONS = [
  { label: "青（新規）", value: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200" },
  { label: "黄（対応中）", value: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200" },
  { label: "緑（解決済）", value: "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200" },
  { label: "赤（クローズ）", value: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200" },
  { label: "紫", value: "bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200" },
  { label: "橙", value: "bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200" },
  { label: "グレー", value: "bg-gray-100 text-gray-800 dark:bg-gray-900 dark:text-gray-200" },
];

export default function StatusesPage() {
  const { data: statuses = [], isLoading } = useIncidentStatuses();
  const createMutation = useCreateIncidentStatus();
  const updateMutation = useUpdateIncidentStatus();
  const deleteMutation = useDeleteIncidentStatus();

  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editing, setEditing] = useState<Geek_incidentstatuses | null>(null);

  const [formName, setFormName] = useState("");
  const [formColor, setFormColor] = useState(COLOR_OPTIONS[0].value);
  const [formOrder, setFormOrder] = useState("");

  const columns: TableColumn<StatusRow>[] = [
    {
      key: "geek_sortorder",
      label: "順序",
      sortable: true,
      width: "80px",
    },
    { key: "geek_name", label: "ステータス名", sortable: true },
    {
      key: "geek_color",
      label: "表示色",
      sortable: false,
      render: (item) => (
        <Badge variant="outline" className={(item.geek_color as string) || ""}>
          {item.geek_name as string}
        </Badge>
      ),
    },
    {
      key: "geek_incidentstatusid",
      label: "操作",
      sortable: false,
      render: (item) => (
        <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            onClick={() => startEdit(item as Geek_incidentstatuses)}
          >
            <Pencil className="h-3.5 w-3.5" />
          </Button>
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button variant="ghost" size="icon" className="h-8 w-8">
                <Trash2 className="h-3.5 w-3.5 text-destructive" />
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent className="z-[400]">
              <AlertDialogHeader>
                <AlertDialogTitle>ステータスを削除しますか？</AlertDialogTitle>
                <AlertDialogDescription>この操作は取り消せません。</AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>キャンセル</AlertDialogCancel>
                <AlertDialogAction
                  onClick={() => handleDelete(item.geek_incidentstatusid as string)}
                >
                  削除
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      ),
    },
  ];

  const resetForm = () => {
    setFormName(""); setFormColor(COLOR_OPTIONS[0].value); setFormOrder("");
    setEditing(null);
  };

  const startEdit = (s: Geek_incidentstatuses) => {
    setEditing(s);
    setFormName(s.geek_name || "");
    setFormColor(s.geek_color || COLOR_OPTIONS[0].value);
    setFormOrder(s.geek_sortorder != null ? String(s.geek_sortorder) : "");
    setIsFormOpen(true);
  };

  const handleSave = () => {
    if (!formName.trim()) { toast.error("ステータス名は必須です"); return; }
    const payload = {
      geek_name: formName.trim(),
      geek_color: formColor,
      geek_sortorder: formOrder ? Number(formOrder) : undefined,
    };
    if (editing) {
      updateMutation.mutate(
        { id: editing.geek_incidentstatusid, changes: payload },
        {
          onSuccess: () => { toast.success("ステータスを更新しました"); setIsFormOpen(false); resetForm(); },
          onError: () => toast.error("更新に失敗しました"),
        },
      );
    } else {
      createMutation.mutate(payload, {
        onSuccess: () => { toast.success("ステータスを登録しました"); setIsFormOpen(false); resetForm(); },
        onError: () => toast.error("登録に失敗しました"),
      });
    }
  };

  const handleDelete = (id: string) => {
    deleteMutation.mutate(id, {
      onSuccess: () => toast.success("ステータスを削除しました"),
      onError: () => toast.error("削除に失敗しました"),
    });
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>ステータスマスタ</CardTitle>
          <Button onClick={() => { resetForm(); setIsFormOpen(true); }}>
            <Plus className="mr-1 h-4 w-4" /> 新規登録
          </Button>
        </CardHeader>
        <CardContent>
          <ListTable
            data={statuses as StatusRow[]}
            columns={columns}
            searchKeys={["geek_name"]}
          />
        </CardContent>
      </Card>

      <FormModal
        open={isFormOpen}
        onOpenChange={(open) => { setIsFormOpen(open); if (!open) resetForm(); }}
        title={editing ? "ステータス編集" : "ステータス登録"}
        onSave={handleSave}
        saveLabel={editing ? "更新" : "登録"}
      >
        <FormSection title="基本情報">
          <FormColumns columns={2}>
            <div className="space-y-2">
              <Label>ステータス名 *</Label>
              <Input value={formName} onChange={(e) => setFormName(e.target.value)} placeholder="例: 対応中" />
            </div>
            <div className="space-y-2">
              <Label>表示順</Label>
              <Input
                type="number"
                value={formOrder}
                onChange={(e) => setFormOrder(e.target.value)}
                placeholder="例: 1"
              />
            </div>
          </FormColumns>
          <div className="space-y-2">
            <Label>表示色</Label>
            <div className="grid grid-cols-2 gap-2">
              {COLOR_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setFormColor(opt.value)}
                  className={`flex items-center gap-2 p-2 rounded-md border text-left transition-colors ${
                    formColor === opt.value ? "border-primary ring-2 ring-primary/20" : "border-border hover:border-primary/50"
                  }`}
                >
                  <Badge variant="outline" className={opt.value}>{opt.label}</Badge>
                </button>
              ))}
            </div>
          </div>
          <div className="space-y-1">
            <Label>プレビュー</Label>
            <div className="p-3 rounded-md border bg-muted/30">
              <Badge variant="outline" className={formColor}>{formName || "ステータス名"}</Badge>
            </div>
          </div>
        </FormSection>
      </FormModal>
    </div>
  );
}
