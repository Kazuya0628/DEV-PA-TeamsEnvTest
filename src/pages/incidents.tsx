import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Pencil, Trash2 } from "lucide-react";
import { ListTable } from "@/components/list-table";
import type { TableColumn, FilterConfig } from "@/components/list-table";
import { FormModal, FormColumns, FormSection } from "@/components/form-modal";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Combobox } from "@/components/ui/combobox";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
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
import {
  useAssignees,
  useCategories,
  useCreateIncident,
  useDeleteIncident,
  useIncidentStatuses,
  useIncidents,
  useItAssets,
  usePriorities,
  useUpdateIncident,
} from "@/hooks/use-incidents";
import type { Geek_incidents } from "@/generated/models/Geek_incidentsModel";
import { toast } from "sonner";

type IncidentRow = Geek_incidents & Record<string, unknown>;

export default function IncidentsPage() {
  const navigate = useNavigate();

  const { data: incidents = [], isLoading } = useIncidents();
  const { data: categories = [] } = useCategories();
  const { data: priorities = [] } = usePriorities();
  const { data: assignees = [] } = useAssignees();
  const { data: statuses = [] } = useIncidentStatuses();
  const { data: assets = [] } = useItAssets();

  const createMutation = useCreateIncident();
  const updateMutation = useUpdateIncident();
  const deleteMutation = useDeleteIncident();

  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editing, setEditing] = useState<Geek_incidents | null>(null);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [statusId, setStatusId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [priorityId, setPriorityId] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [assetId, setAssetId] = useState("");

  const categoryMap = useMemo(() => {
    const m = new Map<string, string>();
    categories.forEach((c) => m.set(c.geek_incidentcategoryid, c.geek_name));
    return m;
  }, [categories]);

  const priorityMap = useMemo(() => {
    const m = new Map<string, string>();
    priorities.forEach((p) => m.set(p.geek_priorityid, p.geek_name));
    return m;
  }, [priorities]);

  const assigneeMap = useMemo(() => {
    const m = new Map<string, string>();
    assignees.forEach((a) => m.set(a.geek_assigneeid, a.geek_name));
    return m;
  }, [assignees]);

  const statusMap = useMemo(() => {
    const m = new Map<string, { name: string; color: string }>();
    statuses.forEach((s) => m.set(s.geek_incidentstatusid, { name: s.geek_name, color: s.geek_color || "" }));
    return m;
  }, [statuses]);

  const statusFilterOptions = useMemo(
    () => statuses.map((s) => ({ value: s.geek_incidentstatusid, label: s.geek_name })),
    [statuses],
  );

  const categoryFilterOptions = useMemo(
    () =>
      categories.map((c) => ({
        value: c.geek_incidentcategoryid,
        label: c.geek_name,
      })),
    [categories],
  );

  const tableFilters: FilterConfig<IncidentRow>[] = useMemo(
    () => [
      {
        key: "_geek_statusid_value" as keyof IncidentRow,
        label: "ステータス",
        placeholder: "ステータス",
        options: statusFilterOptions,
      },
      {
        key: "_geek_categoryid_value" as keyof IncidentRow,
        label: "カテゴリ",
        placeholder: "カテゴリ",
        options: categoryFilterOptions,
      },
    ],
    [statusFilterOptions, categoryFilterOptions],
  );

  const assigneeOptions = useMemo(
    () => assignees.map((a) => ({ value: a.geek_assigneeid, label: a.geek_name })),
    [assignees],
  );

  const columns: TableColumn<IncidentRow>[] = [
    {
      key: "geek_name",
      label: "タイトル",
      sortable: true,
    },
    {
      key: "_geek_statusid_value",
      label: "ステータス",
      sortable: false,
      render: (item) => {
        const id = item._geek_statusid_value as string | undefined;
        if (!id) return <span className="text-muted-foreground text-xs">未設定</span>;
        const s = statusMap.get(id);
        return s ? (
          <Badge variant="outline" className={s.color}>{s.name}</Badge>
        ) : null;
      },
    },
    {
      key: "_geek_categoryid_value",
      label: "カテゴリ",
      sortable: false,
      render: (item) => {
        const id = item._geek_categoryid_value as string | undefined;
        return id ? categoryMap.get(id) || "" : "";
      },
    },
    {
      key: "_geek_priorityid_value",
      label: "優先度",
      sortable: false,
      render: (item) => {
        const id = item._geek_priorityid_value as string | undefined;
        return id ? priorityMap.get(id) || "" : "";
      },
    },
    {
      key: "_geek_assigneeid_value",
      label: "担当者",
      sortable: false,
      render: (item) => {
        const id = item._geek_assigneeid_value as string | undefined;
        return id ? (assigneeMap.get(id) || "") : "未割当";
      },
    },
    {
      key: "createdon",
      label: "作成日時",
      sortable: true,
      render: (item) => {
        const v = item.createdon;
        return v ? new Date(v).toLocaleString("ja-JP") : "";
      },
    },
    {
      key: "geek_incidentid",
      label: "操作",
      sortable: false,
      render: (item) => (
        <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            onClick={() => startEdit(item as Geek_incidents)}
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
                <AlertDialogTitle>インシデントを削除しますか？</AlertDialogTitle>
                <AlertDialogDescription>
                  この操作は取り消せません。
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>キャンセル</AlertDialogCancel>
                <AlertDialogAction onClick={() => handleDelete(item.geek_incidentid)}>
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
    setTitle("");
    setDescription("");
    setStatusId("");
    setCategoryId("");
    setPriorityId("");
    setAssigneeId("");
    setAssetId("");
    setEditing(null);
  };

  const startEdit = (incident: Geek_incidents) => {
    setEditing(incident);
    setTitle(incident.geek_name || "");
    setDescription(incident.geek_description || "");
    setStatusId(incident._geek_statusid_value || "");
    setCategoryId(incident._geek_categoryid_value || "");
    setPriorityId(incident._geek_priorityid_value || "");
    setAssigneeId(incident._geek_assigneeid_value || "");
    setAssetId(incident._geek_itassetid_value || "");
    setIsFormOpen(true);
  };

  const buildPayload = (): Record<string, unknown> => {
    const payload: Record<string, unknown> = {
      geek_name: title.trim(),
      geek_description: description.trim() || undefined,
    };

    if (statusId) {
      payload["geek_statusid@odata.bind"] = `/geek_incidentstatuses(${statusId})`;
    }
    if (categoryId) {
      payload["geek_categoryid@odata.bind"] = `/geek_incidentcategories(${categoryId})`;
    }
    if (priorityId) {
      payload["geek_priorityid@odata.bind"] = `/geek_priorities(${priorityId})`;
    }
    if (assigneeId) {
      payload["geek_assigneeid@odata.bind"] = `/geek_assignees(${assigneeId})`;
    }
    if (assetId) {
      payload["geek_itassetid@odata.bind"] = `/geek_itassets(${assetId})`;
    }

    return payload;
  };

  const handleSave = () => {
    if (!title.trim()) {
      toast.error("タイトルは必須です");
      return;
    }

    const payload = buildPayload();

    if (editing) {
      updateMutation.mutate(
        { id: editing.geek_incidentid, changes: payload },
        {
          onSuccess: () => {
            toast.success("インシデントを更新しました");
            setIsFormOpen(false);
            resetForm();
          },
          onError: () => toast.error("更新に失敗しました"),
        },
      );
      return;
    }

    createMutation.mutate(payload, {
      onSuccess: () => {
        toast.success("インシデントを作成しました");
        setIsFormOpen(false);
        resetForm();
      },
      onError: () => toast.error("作成に失敗しました"),
    });
  };

  const handleDelete = (id: string) => {
    deleteMutation.mutate(id, {
      onSuccess: () => toast.success("インシデントを削除しました"),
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
          <CardTitle>インシデント一覧</CardTitle>
          <Button
            onClick={() => {
              resetForm();
              setIsFormOpen(true);
            }}
          >
            <Plus className="mr-1 h-4 w-4" /> 新規作成
          </Button>
        </CardHeader>
        <CardContent>
          <ListTable
            data={incidents as IncidentRow[]}
            columns={columns}
            searchKeys={["geek_name", "geek_description"]}
            filters={tableFilters}
            onRowClick={(row) => navigate(`/incidents/${row.geek_incidentid}`)}
          />
        </CardContent>
      </Card>

      <FormModal
        open={isFormOpen}
        onOpenChange={(open) => {
          setIsFormOpen(open);
          if (!open) resetForm();
        }}
        title={editing ? "インシデント編集" : "インシデント作成"}
        maxWidth="2xl"
        onSave={handleSave}
        saveLabel={editing ? "更新" : "作成"}
      >
        <FormSection title="基本情報">
          <FormColumns columns={2}>
            <div className="space-y-2">
              <Label>タイトル *</Label>
              <Input value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>ステータス</Label>
              <Select value={statusId} onValueChange={setStatusId}>
                <SelectTrigger>
                  <SelectValue placeholder="選択" />
                </SelectTrigger>
                <SelectContent className="z-[500]">
                  {statuses.map((s) => (
                    <SelectItem key={s.geek_incidentstatusid} value={s.geek_incidentstatusid}>
                      {s.geek_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </FormColumns>

          <div className="space-y-2">
            <Label>内容</Label>
            <Textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={5}
            />
          </div>
        </FormSection>

        <FormSection title="関連情報（任意）">
          <FormColumns columns={2}>
            <div className="space-y-2">
              <Label>カテゴリ</Label>
              <Select value={categoryId} onValueChange={setCategoryId}>
                <SelectTrigger>
                  <SelectValue placeholder="選択" />
                </SelectTrigger>
                <SelectContent className="z-[500]">
                  {categories.map((c) => (
                    <SelectItem key={c.geek_incidentcategoryid} value={c.geek_incidentcategoryid}>
                      {c.geek_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label>優先度</Label>
              <Select value={priorityId} onValueChange={setPriorityId}>
                <SelectTrigger>
                  <SelectValue placeholder="選択" />
                </SelectTrigger>
                <SelectContent className="z-[500]">
                  {priorities.map((p) => (
                    <SelectItem key={p.geek_priorityid} value={p.geek_priorityid}>
                      {p.geek_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </FormColumns>

          <FormColumns columns={2}>
            <div className="space-y-2">
              <Label>担当者</Label>
              <Combobox
                options={assigneeOptions}
                value={assigneeId}
                onValueChange={setAssigneeId}
                placeholder="担当者を選択"
                searchPlaceholder="名前を検索..."
                contentClassName="z-[500]"
              />
            </div>

            <div className="space-y-2">
              <Label>IT 資産</Label>
              <Select value={assetId} onValueChange={setAssetId}>
                <SelectTrigger>
                  <SelectValue placeholder="選択" />
                </SelectTrigger>
                <SelectContent className="z-[500]">
                  {assets.map((a) => (
                    <SelectItem key={a.geek_itassetid} value={a.geek_itassetid}>
                      {a.geek_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </FormColumns>
        </FormSection>
      </FormModal>
    </div>
  );
}
