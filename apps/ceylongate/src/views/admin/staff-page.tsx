import { useState, type FormEvent } from "react";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useI18n } from "@/lib/i18n/context";
import { useInviteStaff, useMe, useRoles, useStaffList, useUpdateStaff } from "@/lib/queries";
import { cn } from "@/lib/utils";
import { AdminPortal } from "@/views/admin/admin-portal";

type Option = { value: string; label: string };

const ADMIN_ONLY_ROLES = new Set(["platform_admin", "auditor", "dept_admin"]);

function SelectField({
  id,
  label,
  items,
  value,
  onChange,
}: {
  id: string;
  label: string;
  items: Option[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <Field>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <Select items={items} value={value} onValueChange={(next) => next && onChange(next)}>
        <SelectTrigger id={id} className="w-full">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {items.map((item) => (
            <SelectItem key={item.value} value={item.value}>
              {item.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </Field>
  );
}

export function StaffPage() {
  const { t, formatDateTime, formatStatus, localizeApiError } = useI18n();
  const me = useMe().data;
  const isPlatformAdmin = me?.staff?.role === "platform_admin";
  const myDepartment = me?.staff?.department_id ?? "";

  const [search, setSearch] = useState("");
  const [selectedDept, setSelectedDept] = useState("all");
  const effectiveDepartment = isPlatformAdmin ? selectedDept : myDepartment || "all";

  const staffList = useStaffList(effectiveDepartment, search);
  const rolesQuery = useRoles();
  const inviteStaff = useInviteStaff();
  const updateStaff = useUpdateStaff();

  const rolesData = rolesQuery.data;
  const departmentOptions: Option[] = [
    ...(isPlatformAdmin ? [{ value: "all", label: t("admin.staff.allDepartments") }] : []),
    ...(rolesData?.departments
      .filter((dept) => isPlatformAdmin || dept.id === myDepartment)
      .map((dept) => ({ value: dept.id, label: dept.name })) ?? []),
  ];

  const availableOffices: Option[] =
    rolesData?.offices
      .filter((office) => isPlatformAdmin || office.department_id === myDepartment)
      .map((office) => ({
        value: office.id,
        label: `${office.department_id} · ${office.name}`,
      })) ?? [];

  const availableRoles: Option[] =
    rolesData?.roles
      .filter((role) => isPlatformAdmin || !ADMIN_ONLY_ROLES.has(role.role))
      .map((role) => ({ value: role.role, label: role.label })) ?? [];

  const [inviteName, setInviteName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteOffice, setInviteOffice] = useState("");
  const [inviteRole, setInviteRole] = useState("");

  const resolvedOffice = inviteOffice || availableOffices[0]?.value || "";
  const resolvedRole = inviteRole || availableRoles[0]?.value || "";

  function handleInvite(event: FormEvent) {
    event.preventDefault();
    if (!resolvedOffice || !resolvedRole) return;
    inviteStaff.mutate(
      {
        name: inviteName.trim(),
        email: inviteEmail.trim(),
        office_id: resolvedOffice,
        role: resolvedRole,
      },
      {
        onSuccess: () => {
          setInviteName("");
          setInviteEmail("");
        },
      },
    );
  }

  const allRoles = rolesData?.roles ?? [];
  const permissionNames = Array.from(
    new Set(rolesData?.permissions.map((row) => row.permission) ?? []),
  );

  function grantText(role: string, permission: string): string | null {
    const match = rolesData?.permissions.find(
      (row) => row.role === role && row.permission === permission,
    );
    if (!match) return null;
    if (match.qualifier) return match.qualifier;
    if (match.scope_rule === "own_department") return t("admin.staff.ownDept");
    if (match.scope_rule === "own_actions") return t("admin.staff.ownActions");
    return t("admin.staff.all");
  }

  const ownDeptLabel = t("admin.staff.ownDept");
  const ownActionsLabel = t("admin.staff.ownActions");

  return (
    <AdminPortal>
      <PageHeader
        eyebrow={
          isPlatformAdmin
            ? t("admin.staff.eyebrowAll")
            : t("admin.staff.eyebrowDept", {
                dept: me?.staff?.department ?? t("admin.staff.defaultDept"),
              })
        }
        title={t("admin.staff.title")}
        description={t("admin.staff.description")}
        action={
          <a href="#add" className={buttonVariants({ size: "lg" })}>
            {t("admin.staff.addStaffButton")}
          </a>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>{t("admin.staff.cardTitle")}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {updateStaff.error && (
            <Alert variant="destructive">
              <AlertDescription>{localizeApiError(updateStaff.error)}</AlertDescription>
            </Alert>
          )}
          <div className="grid gap-4 sm:grid-cols-2 lg:max-w-xl">
            <Field>
              <FieldLabel htmlFor="staff-search">{t("admin.staff.searchLabel")}</FieldLabel>
              <Input
                id="staff-search"
                type="search"
                placeholder={t("admin.staff.searchPlaceholder")}
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </Field>
            {departmentOptions.length > 0 && (
              <SelectField
                id="staff-department"
                label={t("admin.staff.departmentLabel")}
                items={departmentOptions}
                value={effectiveDepartment}
                onChange={setSelectedDept}
              />
            )}
          </div>
          {(staffList.data?.length ?? 0) > 0 ? (
            <Table className="min-w-180">
              <TableHeader>
                <TableRow>
                  <TableHead>{t("admin.staff.colName")}</TableHead>
                  <TableHead>{t("admin.staff.colOffice")}</TableHead>
                  <TableHead>{t("admin.staff.colRole")}</TableHead>
                  <TableHead>{t("admin.staff.colMfa")}</TableHead>
                  <TableHead>{t("admin.staff.colLastActive")}</TableHead>
                  <TableHead>{t("admin.staff.colStatus")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {staffList.data?.map((member) => {
                  const isSelf = member.id === me?.staff?.id;
                  const suspended = member.status === "suspended";
                  return (
                    <TableRow key={member.id}>
                      <TableCell className="text-foreground">
                        <div>{member.name}</div>
                        <div className="text-xs text-muted-foreground">{member.email}</div>
                      </TableCell>
                      <TableCell>{member.office}</TableCell>
                      <TableCell>{member.role_label}</TableCell>
                      <TableCell
                        className={member.mfa_enabled ? "text-primary" : "text-destructive"}
                      >
                        {member.mfa_enabled ? t("admin.staff.mfaOn") : t("admin.staff.mfaNotSetUp")}
                      </TableCell>
                      <TableCell>
                        {member.last_active_at
                          ? formatDateTime(member.last_active_at)
                          : t("admin.staff.invitedAt", { date: formatDateTime(member.invited_at) })}
                      </TableCell>
                      <TableCell>
                        <div className="flex items-center gap-2">
                          <span className={cn(suspended && "text-destructive")}>
                            {formatStatus(member.status)}
                          </span>
                          {!isSelf && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={updateStaff.isPending}
                              onClick={() =>
                                updateStaff.mutate({
                                  id: member.id,
                                  status: suspended ? "active" : "suspended",
                                })
                              }
                            >
                              {suspended ? t("admin.staff.activate") : t("admin.staff.suspend")}
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          ) : (
            <Note>
              {staffList.isPending ? t("admin.staff.loadingStaff") : t("admin.staff.noStaffMatch")}
            </Note>
          )}
        </CardContent>
      </Card>

      <div className="grid items-start gap-4 2xl:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader>
            <CardTitle>{t("admin.staff.rolesTitle")}</CardTitle>
            <CardDescription>{t("admin.staff.rolesDescription")}</CardDescription>
          </CardHeader>
          <CardContent>
            {allRoles.length > 0 ? (
              <Table className="min-w-160">
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("admin.staff.colPermission")}</TableHead>
                    {allRoles.map((role) => (
                      <TableHead key={role.role}>{role.label}</TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {permissionNames.map((permission) => (
                    <TableRow key={permission}>
                      <TableCell className="text-foreground">
                        {permission.replace(/_/g, " ")}
                      </TableCell>
                      {allRoles.map((role) => {
                        const grant = grantText(role.role, permission);
                        return (
                          <TableCell
                            key={role.role}
                            className={cn(
                              grant &&
                                grant !== ownActionsLabel &&
                                grant !== ownDeptLabel &&
                                "font-semibold text-primary",
                              !grant && "text-muted-foreground",
                            )}
                          >
                            {grant ?? "—"}
                          </TableCell>
                        );
                      })}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            ) : (
              <Note>
                {rolesQuery.isPending
                  ? t("admin.staff.loadingRoles")
                  : t("admin.staff.rolesUnavailable")}
              </Note>
            )}
          </CardContent>
        </Card>

        <Card id="add" className="self-start">
          <CardHeader>
            <CardTitle>{t("admin.staff.addTitle")}</CardTitle>
            <CardDescription>{t("admin.staff.addDescription")}</CardDescription>
          </CardHeader>
          <form onSubmit={handleInvite} className="contents">
            <CardContent>
              <FieldGroup className="max-w-xl">
                {inviteStaff.error && (
                  <Alert variant="destructive">
                    <AlertDescription>{localizeApiError(inviteStaff.error)}</AlertDescription>
                  </Alert>
                )}
                {inviteStaff.data && (
                  <Alert role="status">
                    <AlertDescription>
                      {t("admin.staff.inviteSent", { email: inviteStaff.data.email })}
                    </AlertDescription>
                  </Alert>
                )}
                <Field>
                  <FieldLabel htmlFor="new-name">{t("admin.staff.fullName")}</FieldLabel>
                  <Input
                    id="new-name"
                    name="name"
                    required
                    minLength={2}
                    value={inviteName}
                    onChange={(event) => setInviteName(event.target.value)}
                    placeholder="e.g. T. Gunasekara"
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="new-email">{t("admin.staff.officialEmail")}</FieldLabel>
                  <Input
                    id="new-email"
                    name="email"
                    type="email"
                    required
                    autoCorrect="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    value={inviteEmail}
                    onChange={(event) => setInviteEmail(event.target.value)}
                    placeholder="t.gunasekara@wildlife.gov.lk"
                  />
                  <FieldDescription>{t("admin.staff.govEmailHint")}</FieldDescription>
                </Field>
                {availableOffices.length > 0 && (
                  <SelectField
                    id="new-office"
                    label={t("admin.staff.deptAndOffice")}
                    items={availableOffices}
                    value={resolvedOffice}
                    onChange={setInviteOffice}
                  />
                )}
                {availableRoles.length > 0 && (
                  <SelectField
                    id="new-role"
                    label={t("admin.staff.colRole")}
                    items={availableRoles}
                    value={resolvedRole}
                    onChange={setInviteRole}
                  />
                )}
              </FieldGroup>
            </CardContent>
            <CardFooter>
              <Button
                type="submit"
                size="lg"
                disabled={inviteStaff.isPending || !resolvedOffice || !resolvedRole}
              >
                {inviteStaff.isPending ? t("admin.staff.sending") : t("admin.staff.sendInvitation")}
              </Button>
            </CardFooter>
          </form>
        </Card>
      </div>
    </AdminPortal>
  );
}
