import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ListTable } from "@/components/list-table";
import type { TableColumn } from "@/components/list-table";
import { FormModal, FormSection } from "@/components/form-modal";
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
  useCategories,
  useCreateCategory,
  useUpdateCategory,
  useDeleteCategory,
} from "@/hooks/use-incidents";
import type { Geek_incidentcategories } from "@/generated/models/Geek_incidentcategoriesModel";
import { toast } from "sonner";

type CategoryRow = Geek_incidentcategories & Record<string, unknown>;

export default function CategoriesPage() {
  const { data: categories = [], isLoading } = useCategories();
  const createMutation = useCreateCategory();
  const updateMutation = useUpdateCategory();
  const deleteMutation = useDeleteCategory();

  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editing, setEditing] = useState<Geek_incidentcategories | null>(null);

  const [formName, setFormName] = useState("");
  const [formDesc, setFormDesc] = useState("");

  const columns: TableColumn<CategoryRow>[] = [
    { key: "geek_name", label: "カテゴリ名", sortable: true },
    { key: "geek_description", label: "説明", sortable: false },
    {
      key: "geek_incidentcategoryid",
      label: "操作",
      sortable: false,
      render: (item) => (
        <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            onClick={() => startEdit(item as Geek_incidentcategories)}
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
                <AlertDialogTitle>カテゴリを削除しますか？</AlertDialogTitle>
                <AlertDialogDescription>この操作は取り消せません。</AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>キャンセル</AlertDialogCancel>
                <AlertDialogAction
                  onClick={() => handleDelete(item.geek_incidentcategoryid as string)}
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
    setFormName(""); setFormDesc("");
    setEditing(null);
  };

  const startEdit = (c: Geek_incidentcategories) => {
    setEditing(c);
    setFormName(c.geek_name || "");
    setFormDesc(c.geek_description || "");
    setIsFormOpen(true);
  };

  const handleSave = () => {
    if (!formName.trim()) { toast.error("カテゴリ名は必須です"); return; }
    const payload = {
      geek_name: formName.trim(),
      geek_description: formDesc.trim() || undefined,
    };
    if (editing) {
      updateMutation.mutate(
        { id: editing.geek_incidentcategoryid, changes: payload },
        {
          onSuccess: () => { toast.success("カテゴリを更新しました"); setIsFormOpen(false); resetForm(); },
          onError: () => toast.error("更新に失敗しました"),
        },
      );
    } else {
      createMutation.mutate(payload, {
        onSuccess: () => { toast.success("カテゴリを登録しました"); setIsFormOpen(false); resetForm(); },
        onError: () => toast.error("登録に失敗しました"),
      });
    }
  };

  const handleDelete = (id: string) => {
    deleteMutation.mutate(id, {
      onSuccess: () => toast.success("カテゴリを削除しました"),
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
          <CardTitle>カテゴリマスタ</CardTitle>
          <Button onClick={() => { resetForm(); setIsFormOpen(true); }}>
            <Plus className="mr-1 h-4 w-4" /> 新規登録
          </Button>
        </CardHeader>
        <CardContent>
          <ListTable
            data={categories as CategoryRow[]}
            columns={columns}
            searchKeys={["geek_name", "geek_description"]}
          />
        </CardContent>
      </Card>

      <FormModal
        open={isFormOpen}
        onOpenChange={(open) => { setIsFormOpen(open); if (!open) resetForm(); }}
        title={editing ? "カテゴリ編集" : "カテゴリ登録"}
        onSave={handleSave}
        saveLabel={editing ? "更新" : "登録"}
      >
        <FormSection title="基本情報">
          <div className="space-y-2">
            <Label>カテゴリ名 *</Label>
            <Input value={formName} onChange={(e) => setFormName(e.target.value)} placeholder="例: ネットワーク障害" />
          </div>
          <div className="space-y-2">
            <Label>説明</Label>
            <Textarea
              value={formDesc}
              onChange={(e) => setFormDesc(e.target.value)}
              rows={3}
              placeholder="カテゴリの説明"
            />
          </div>
        </FormSection>
      </FormModal>
    </div>
  );
}
