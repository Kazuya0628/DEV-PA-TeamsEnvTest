import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, MessageSquarePlus, Save } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  useAssignees,
  useCategories,
  useCreateIncidentComment,
  useIncident,
  useIncidentComments,
  useIncidentStatuses,
  usePriorities,
  useUpdateIncident,
} from "@/hooks/use-incidents";
import { toast } from "sonner";

export default function IncidentDetailPage() {
  const navigate = useNavigate();
  const { id = "" } = useParams<{ id: string }>();

  const { data: incident, isLoading } = useIncident(id);
  const { data: comments = [] } = useIncidentComments(id);
  const { data: categories = [] } = useCategories();
  const { data: priorities = [] } = usePriorities();
  const { data: assignees = [] } = useAssignees();
  const { data: statuses = [] } = useIncidentStatuses();

  const updateMutation = useUpdateIncident();
  const createCommentMutation = useCreateIncidentComment();

  const [statusId, setStatusId] = useState("");
  const [commentText, setCommentText] = useState("");

  useEffect(() => {
    if (incident?._geek_statusid_value) {
      setStatusId(incident._geek_statusid_value);
    }
  }, [incident?._geek_statusid_value]);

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

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent" />
      </div>
    );
  }

  if (!incident) {
    return (
      <div className="space-y-4">
        <Button variant="outline" onClick={() => navigate("/incidents")}> 
          <ArrowLeft className="mr-1 h-4 w-4" /> 一覧へ戻る
        </Button>
        <Card>
          <CardContent className="py-10 text-center text-muted-foreground">
            インシデントが見つかりませんでした。
          </CardContent>
        </Card>
      </div>
    );
  }

  const handleStatusSave = () => {
    if (!statusId) { toast.error("ステータスを選択してください"); return; }
    updateMutation.mutate(
      { id, changes: { "geek_statusid@odata.bind": `/geek_incidentstatuses(${statusId})` } },
      {
        onSuccess: () => toast.success("ステータスを更新しました"),
        onError: () => toast.error("ステータス更新に失敗しました"),
      },
    );
  };

  const handleAddComment = () => {
    const content = commentText.trim();
    if (!content) {
      toast.error("コメント内容を入力してください");
      return;
    }

    createCommentMutation.mutate(
      {
        incidentId: id,
        payload: {
          geek_name: content.slice(0, 200),
          geek_content: content,
          "geek_incidentid@odata.bind": `/geek_incidents(${id})`,
        },
      },
      {
        onSuccess: () => {
          setCommentText("");
          toast.success("コメントを追加しました");
        },
        onError: () => toast.error("コメント追加に失敗しました"),
      },
    );
  };

  const categoryName = incident._geek_categoryid_value
    ? categoryMap.get(incident._geek_categoryid_value) || ""
    : "";
  const priorityName = incident._geek_priorityid_value
    ? priorityMap.get(incident._geek_priorityid_value) || ""
    : "";
  const assigneeName = incident._geek_assigneeid_value
    ? assigneeMap.get(incident._geek_assigneeid_value) || ""
    : "未割当";
  const currentStatus = incident._geek_statusid_value
    ? statusMap.get(incident._geek_statusid_value)
    : undefined;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <Button variant="outline" onClick={() => navigate("/incidents")}> 
          <ArrowLeft className="mr-1 h-4 w-4" /> 一覧へ戻る
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-xl">{incident.geek_name}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            <div>
              <Label className="text-muted-foreground">ステータス</Label>
              <div className="mt-1">
                {currentStatus ? (
                  <Badge variant="outline" className={currentStatus.color}>{currentStatus.name}</Badge>
                ) : (
                  <span className="text-muted-foreground text-sm">未設定</span>
                )}
              </div>
            </div>
            <div>
              <Label className="text-muted-foreground">優先度</Label>
              <p className="mt-1">{priorityName || "-"}</p>
            </div>
            <div>
              <Label className="text-muted-foreground">カテゴリ</Label>
              <p className="mt-1">{categoryName || "-"}</p>
            </div>
            <div>
              <Label className="text-muted-foreground">担当者</Label>
              <p className="mt-1">{assigneeName || "-"}</p>
            </div>
            <div>
              <Label className="text-muted-foreground">作成者</Label>
              <p className="mt-1">{incident.createdbyname || "-"}</p>
            </div>
            <div>
              <Label className="text-muted-foreground">作成日時</Label>
              <p className="mt-1">
                {incident.createdon ? new Date(incident.createdon).toLocaleString("ja-JP") : "-"}
              </p>
            </div>
          </div>

          <div>
            <Label className="text-muted-foreground">内容</Label>
            <p className="mt-1 whitespace-pre-wrap">{incident.geek_description || "-"}</p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">ステータス更新</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col md:flex-row gap-3">
          <Select value={statusId} onValueChange={setStatusId}>
            <SelectTrigger className="md:w-[220px]">
              <SelectValue placeholder="ステータスを選択" />
            </SelectTrigger>
            <SelectContent className="z-[500]">
              {statuses.map((s) => (
                <SelectItem key={s.geek_incidentstatusid} value={s.geek_incidentstatusid}>
                  {s.geek_name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Button onClick={handleStatusSave} disabled={updateMutation.isPending}>
            <Save className="mr-1 h-4 w-4" /> 更新
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">コメント追加</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Textarea
            value={commentText}
            onChange={(e) => setCommentText(e.target.value)}
            rows={4}
            placeholder="調査メモや対応内容を入力"
          />
          <Button onClick={handleAddComment} disabled={createCommentMutation.isPending}>
            <MessageSquarePlus className="mr-1 h-4 w-4" /> コメントを追加
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">コメント履歴 ({comments.length}件)</CardTitle>
        </CardHeader>
        <CardContent>
          {comments.length === 0 ? (
            <p className="text-sm text-muted-foreground">コメントはまだありません。</p>
          ) : (
            <div className="space-y-3">
              {comments.map((c) => (
                <div key={c.geek_incidentcommentid} className="rounded-md border p-3">
                  <p className="text-sm whitespace-pre-wrap">{c.geek_content || c.geek_name}</p>
                  <p className="mt-2 text-xs text-muted-foreground">
                    {c.createdon ? new Date(c.createdon).toLocaleString("ja-JP") : ""}
                  </p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
