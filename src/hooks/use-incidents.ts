import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { Geek_assignees } from "@/generated/models/Geek_assigneesModel";
import type { Geek_incidentcategories } from "@/generated/models/Geek_incidentcategoriesModel";
import type { Geek_incidentcomments } from "@/generated/models/Geek_incidentcommentsModel";
import type { Geek_incidents } from "@/generated/models/Geek_incidentsModel";
import type { Geek_incidentstatuses } from "@/generated/models/Geek_incidentstatusesModel";
import type { Geek_itassets } from "@/generated/models/Geek_itassetsModel";
import type { Geek_priorities } from "@/generated/models/Geek_prioritiesModel";
import type { Systemusers } from "@/generated/models/SystemusersModel";
import { Geek_assigneesService } from "@/generated/services/Geek_assigneesService";
import { Geek_incidentcategoriesService } from "@/generated/services/Geek_incidentcategoriesService";
import { Geek_incidentcommentsService } from "@/generated/services/Geek_incidentcommentsService";
import { Geek_incidentsService } from "@/generated/services/Geek_incidentsService";
import { Geek_incidentstatusesService } from "@/generated/services/Geek_incidentstatusesService";
import { Geek_itassetsService } from "@/generated/services/Geek_itassetsService";
import { Geek_prioritiesService } from "@/generated/services/Geek_prioritiesService";
import { SystemusersService } from "@/generated/services/SystemusersService";

const INCIDENTS_KEY = ["incidents"] as const;
const CATEGORIES_KEY = ["incident-categories"] as const;
const PRIORITIES_KEY = ["priorities"] as const;
const USERS_KEY = ["system-users"] as const;
const ASSETS_KEY = ["it-assets"] as const;
const ASSIGNEES_KEY = ["assignees"] as const;
const STATUSES_KEY = ["incident-statuses"] as const;

export type IncidentPayload = Record<string, unknown>;
export type AssetPayload = Record<string, unknown>;
export type IncidentCommentPayload = Record<string, unknown>;
export type AssigneePayload = Record<string, unknown>;
export type StatusPayload = Record<string, unknown>;
export type CategoryPayload = Record<string, unknown>;

export function useIncidents() {
  return useQuery<Geek_incidents[]>({
    queryKey: INCIDENTS_KEY,
    queryFn: async () => {
      const result = await Geek_incidentsService.getAll({
        select: [
          "geek_incidentid",
          "geek_name",
          "geek_description",
          "geek_status",
          "geek_resolvedon",
          "geek_resolution",
          "createdon",
          "modifiedon",
          "_createdby_value",
          "_geek_assigneeid_value",
          "_geek_categoryid_value",
          "_geek_priorityid_value",
          "_geek_itassetid_value",
          "_geek_statusid_value",
        ],
        orderBy: ["createdon desc"],
      });
      return result.data || [];
    },
  });
}

export function useIncident(id: string) {
  return useQuery<Geek_incidents | null>({
    queryKey: [...INCIDENTS_KEY, id],
    enabled: !!id,
    queryFn: async () => {
      const result = await Geek_incidentsService.get(id, {
        select: [
          "geek_incidentid",
          "geek_name",
          "geek_description",
          "geek_status",
          "geek_resolvedon",
          "geek_resolution",
          "createdon",
          "modifiedon",
          "_createdby_value",
          "_geek_assigneeid_value",
          "_geek_categoryid_value",
          "_geek_priorityid_value",
          "_geek_itassetid_value",
          "_geek_statusid_value",
        ],
      });
      return result.data || null;
    },
  });
}

export function useCreateIncident() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: IncidentPayload) => {
      const result = await Geek_incidentsService.create(
        payload as Parameters<typeof Geek_incidentsService.create>[0],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: INCIDENTS_KEY });
    },
  });
}

export function useUpdateIncident() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      id,
      changes,
    }: {
      id: string;
      changes: IncidentPayload;
    }) => {
      const result = await Geek_incidentsService.update(
        id,
        changes as Parameters<typeof Geek_incidentsService.update>[1],
      );
      return result.data;
    },
    onSuccess: (_, vars) => {
      void queryClient.invalidateQueries({ queryKey: INCIDENTS_KEY });
      void queryClient.invalidateQueries({ queryKey: [...INCIDENTS_KEY, vars.id] });
    },
  });
}

export function useDeleteIncident() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await Geek_incidentsService.delete(id);
      return id;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: INCIDENTS_KEY });
    },
  });
}

export function useCategories() {
  return useQuery<Geek_incidentcategories[]>({
    queryKey: CATEGORIES_KEY,
    queryFn: async () => {
      const result = await Geek_incidentcategoriesService.getAll({
        select: ["geek_incidentcategoryid", "geek_name", "geek_description"],
        orderBy: ["geek_name asc"],
      });
      return result.data || [];
    },
  });
}

export function usePriorities() {
  return useQuery<Geek_priorities[]>({
    queryKey: PRIORITIES_KEY,
    queryFn: async () => {
      const result = await Geek_prioritiesService.getAll({
        select: ["geek_priorityid", "geek_name", "geek_sortorder"],
        orderBy: ["geek_sortorder asc"],
      });
      return result.data || [];
    },
  });
}

export function useSystemUsers() {
  return useQuery<Systemusers[]>({
    queryKey: USERS_KEY,
    queryFn: async () => {
      const result = await SystemusersService.getAll({
        select: ["systemuserid", "fullname", "internalemailaddress", "isdisabled"],
        filter: "isdisabled eq false",
        orderBy: ["fullname asc"],
      });
      return result.data || [];
    },
  });
}

export function useAssignees() {
  return useQuery<Geek_assignees[]>({
    queryKey: ASSIGNEES_KEY,
    queryFn: async () => {
      const result = await Geek_assigneesService.getAll({
        select: ["geek_assigneeid", "geek_name", "geek_email", "geek_department", "geek_phone"],
        orderBy: ["geek_name asc"],
      });
      return result.data || [];
    },
  });
}

export function useCreateAssignee() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: AssigneePayload) => {
      const result = await Geek_assigneesService.create(
        payload as Parameters<typeof Geek_assigneesService.create>[0],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ASSIGNEES_KEY });
    },
  });
}

export function useUpdateAssignee() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, changes }: { id: string; changes: AssigneePayload }) => {
      const result = await Geek_assigneesService.update(
        id,
        changes as Parameters<typeof Geek_assigneesService.update>[1],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ASSIGNEES_KEY });
    },
  });
}

export function useDeleteAssignee() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await Geek_assigneesService.delete(id);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ASSIGNEES_KEY });
    },
  });
}

export function useIncidentStatuses() {
  return useQuery<Geek_incidentstatuses[]>({
    queryKey: STATUSES_KEY,
    queryFn: async () => {
      const result = await Geek_incidentstatusesService.getAll({
        select: ["geek_incidentstatusid", "geek_name", "geek_color", "geek_sortorder"],
        orderBy: ["geek_sortorder asc"],
      });
      return result.data || [];
    },
  });
}

export function useCreateIncidentStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: StatusPayload) => {
      const result = await Geek_incidentstatusesService.create(
        payload as Parameters<typeof Geek_incidentstatusesService.create>[0],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: STATUSES_KEY });
    },
  });
}

export function useUpdateIncidentStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, changes }: { id: string; changes: StatusPayload }) => {
      const result = await Geek_incidentstatusesService.update(
        id,
        changes as Parameters<typeof Geek_incidentstatusesService.update>[1],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: STATUSES_KEY });
    },
  });
}

export function useDeleteIncidentStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await Geek_incidentstatusesService.delete(id);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: STATUSES_KEY });
    },
  });
}

export function useCreateCategory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: CategoryPayload) => {
      const result = await Geek_incidentcategoriesService.create(
        payload as Parameters<typeof Geek_incidentcategoriesService.create>[0],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: CATEGORIES_KEY });
    },
  });
}

export function useUpdateCategory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, changes }: { id: string; changes: CategoryPayload }) => {
      const result = await Geek_incidentcategoriesService.update(
        id,
        changes as Parameters<typeof Geek_incidentcategoriesService.update>[1],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: CATEGORIES_KEY });
    },
  });
}

export function useDeleteCategory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await Geek_incidentcategoriesService.delete(id);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: CATEGORIES_KEY });
    },
  });
}

export function useItAssets() {
  return useQuery<Geek_itassets[]>({
    queryKey: ASSETS_KEY,
    queryFn: async () => {
      const result = await Geek_itassetsService.getAll({
        select: [
          "geek_itassetid",
          "geek_name",
          "geek_assettype",
          "geek_assetnumber",
          "geek_location",
          "geek_manufacturer",
          "geek_model",
          "geek_status",
          "geek_remarks",
          "createdon",
        ],
        orderBy: ["createdon desc"],
      });
      return result.data || [];
    },
  });
}

export function useCreateItAsset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: AssetPayload) => {
      const result = await Geek_itassetsService.create(
        payload as Parameters<typeof Geek_itassetsService.create>[0],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ASSETS_KEY });
    },
  });
}

export function useUpdateItAsset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      id,
      ...changes
    }: {
      id: string;
    } & AssetPayload) => {
      const result = await Geek_itassetsService.update(
        id,
        changes as Parameters<typeof Geek_itassetsService.update>[1],
      );
      return result.data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ASSETS_KEY });
    },
  });
}

export function useDeleteItAsset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await Geek_itassetsService.delete(id);
      return id;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ASSETS_KEY });
    },
  });
}

export function useIncidentComments(incidentId: string) {
  return useQuery<Geek_incidentcomments[]>({
    queryKey: ["incident-comments", incidentId],
    enabled: !!incidentId,
    queryFn: async () => {
      const result = await Geek_incidentcommentsService.getAll({
        select: [
          "geek_incidentcommentid",
          "geek_name",
          "geek_content",
          "createdon",
          "_geek_incidentid_value",
          "_createdby_value",
        ],
        filter: `_geek_incidentid_value eq '${incidentId}'`,
        orderBy: ["createdon desc"],
      });
      return result.data || [];
    },
  });
}

export function useCreateIncidentComment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({
      incidentId: _incidentId,
      payload,
    }: {
      incidentId: string;
      payload: IncidentCommentPayload;
    }) => {
      const result = await Geek_incidentcommentsService.create(
        payload as Parameters<typeof Geek_incidentcommentsService.create>[0],
      );
      return result.data;
    },
    onSuccess: (_, vars) => {
      void queryClient.invalidateQueries({
        queryKey: ["incident-comments", vars.incidentId],
      });
    },
  });
}
