import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
  useAssignees,
  useCreateAssignee,
  useUpdateAssignee,
  useDeleteAssignee,
} from "@/hooks/use-incidents";
import type { Geek_assignees } from "@/generated/models/Geek_assigneesModel";
import { toast } from "sonner";

type AssigneeRow = Geek_assignees & Record<string, unknown>;

export default function AssigneesPage() {
  const { data: assignees = [], isLoading } = useAssignees();
  const createMutation = useCreateAssignee();
  const updateMutation = useUpdateAssignee();
  const deleteMutation = useDeleteAssignee();

  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editing, setEditing] = useState<Geek_assignees | null>(null);

  const [formName, setFormName] = useState("");
  const [formEmail, setFormEmail] = useState("");
  const [formDept, setFormDept] = useState("");
  const [formPhone, setFormPhone] = useState("");

  const columns: TableColumn<AssigneeRow>[] = [
    { key: "geek_name", label: "氏名", sortable: true },
    { key: "geek_department", label: "部署", sortable: true },
    { key: "geek_email", label: "メールアドレス", sortable: false },
    { key: "geek_phone", label: "電話番号", sortable: false },
    {
      key: "geek_assigneeid",
      label: "操作",
      sortable: false,
      render: (item) => (
        <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            onClick={() => startEdit(item as Geek_assignees)}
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
                <AlertDialogTitle>担当者を削除しますか？</AlertDialogTitle>
                <AlertDialogDescription>この操作は取り消せません。</AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>キャンセル</AlertDialogCancel>
                <AlertDialogAction onClick={() => handleDelete(item.geek_assigneeid)}>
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
    setFormName(""); setFormEmail(""); setFormDept(""); setFormPhone("");
    setEditing(null);
  };

  const startEdit = (a: Geek_assignees) => {
    setEditing(a);
    setFormName(a.geek_name || "");
    setFormEmail(a.geek_email || "");
    setFormDept(a.geek_department || "");
    setFormPhone(a.geek_phone || "");
    setIsFormOpen(true);
  };

  const handleSave = () => {
    if (!formName.trim()) { toast.error("氏名は必須です"); return; }
    const payload = {
      geek_name: formName.trim(),
      geek_email: formEmail.trim() || undefined,
      geek_department: formDept.trim() || undefined,
      geek_phone: formPhone.trim() || undefined,
    };
    if (editing) {
      updateMutation.mutate(
        { id: editing.geek_assigneeid, changes: payload },
        {
          onSuccess: () => { toast.success("担当者を更新しました"); setIsFormOpen(false); resetForm(); },
          onError: () => toast.error("更新に失敗しました"),
        },
      );
    } else {
      createMutation.mutate(payload, {
        onSuccess: () => { toast.success("担当者を登録しました"); setIsFormOpen(false); resetForm(); },
        onError: () => toast.error("登録に失敗しました"),
      });
    }
  };

  const handleDelete = (id: string) => {
    deleteMutation.mutate(id, {
      onSuccess: () => toast.success("担当者を削除しました"),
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
          <CardTitle>担当者マスタ</CardTitle>
          <Button onClick={() => { resetForm(); setIsFormOpen(true); }}>
            <Plus className="mr-1 h-4 w-4" /> 新規登録
          </Button>
        </CardHeader>
        <CardContent>
          <ListTable
            data={assignees as AssigneeRow[]}
            columns={columns}
            searchKeys={["geek_name", "geek_department", "geek_email"]}
          />
        </CardContent>
      </Card>

      <FormModal
        open={isFormOpen}
        onOpenChange={(open) => { setIsFormOpen(open); if (!open) resetForm(); }}
        title={editing ? "担当者編集" : "担当者登録"}
        onSave={handleSave}
        saveLabel={editing ? "更新" : "登録"}
      >
        <FormSection title="基本情報">
          <FormColumns columns={2}>
            <div className="space-y-2">
              <Label>氏名 *</Label>
              <Input value={formName} onChange={(e) => setFormName(e.target.value)} placeholder="例: 山田 太郎" />
            </div>
            <div className="space-y-2">
              <Label>部署</Label>
              <Input value={formDept} onChange={(e) => setFormDept(e.target.value)} placeholder="例: IT部門" />
            </div>
          </FormColumns>
          <FormColumns columns={2}>
            <div className="space-y-2">
              <Label>メールアドレス</Label>
              <Input value={formEmail} onChange={(e) => setFormEmail(e.target.value)} placeholder="例: taro@example.com" />
            </div>
            <div className="space-y-2">
              <Label>電話番号</Label>
              <Input value={formPhone} onChange={(e) => setFormPhone(e.target.value)} placeholder="例: 03-1234-5678" />
            </div>
          </FormColumns>
        </FormSection>
      </FormModal>
    </div>
  );
}
