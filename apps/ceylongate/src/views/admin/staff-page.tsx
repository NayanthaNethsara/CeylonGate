import { useState } from "react";
import { PageHeader } from "@/components/typography";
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
import { cn } from "@/lib/utils";
import { AdminPortal } from "@/views/admin/admin-portal";

type Option = { value: string; label: string };

const departments: Option[] = [
  { value: "all", label: "All departments" },
  { value: "wildlife", label: "Wildlife Conservation" },
  { value: "immigration", label: "Immigration and Emigration" },
  { value: "railways", label: "Sri Lanka Railways" },
];

const offices: Option[] = [
  { value: "immigration-kandy", label: "Immigration · Kandy" },
  { value: "immigration-battaramulla", label: "Immigration · Battaramulla" },
  { value: "wildlife-yala", label: "Wildlife · Yala" },
  { value: "railways-kandy", label: "Railways · Kandy" },
];

const roles: Option[] = [
  { value: "immigration-officer", label: "Immigration officer" },
  { value: "wildlife-warden", label: "Wildlife warden" },
  { value: "railways-supervisor", label: "Railways supervisor" },
  { value: "dept-admin", label: "Department admin" },
  { value: "auditor", label: "Auditor" },
];

const staffMembers = [
  {
    name: "K. Perera",
    department: "wildlife",
    office: "Wildlife · Yala",
    role: "Wildlife warden",
    mfa: true,
    lastActive: "Today 07:42",
  },
  {
    name: "R. Jayasinghe",
    department: "immigration",
    office: "Immigration · Battaramulla",
    role: "Immigration officer",
    mfa: true,
    lastActive: "Today 13:58",
  },
  {
    name: "N. Wickramasinghe",
    department: "railways",
    office: "Railways · Kandy",
    role: "Railways supervisor",
    mfa: true,
    lastActive: "Today 11:20",
  },
  {
    name: "D. Silva",
    department: "platform",
    office: "Platform office",
    role: "Auditor",
    mfa: true,
    lastActive: "Today 14:05",
  },
  {
    name: "P. Kumar",
    department: "immigration",
    office: "Immigration · Kandy",
    role: "Immigration officer",
    mfa: false,
    lastActive: "Invited 1 Dec",
  },
];

const roleColumns = [
  "Warden",
  "Immigration",
  "Railways sup.",
  "Dept admin",
  "Platform admin",
  "Auditor",
];

const permissions: { name: string; grants: (string | null)[] }[] = [
  { name: "Publish field updates", grants: ["Yes", null, "Yes", null, null, null] },
  { name: "Decide flagged cases", grants: ["Permits", "ETA", null, null, null, null] },
  { name: "Approve capacity changes", grants: [null, null, "Yes", null, null, null] },
  { name: "Manage staff in own department", grants: [null, null, null, "Yes", "Yes", null] },
  { name: "Propose policy changes", grants: [null, null, null, "Own dept", "Yes", null] },
  { name: "Approve partners and revoke", grants: [null, null, null, null, "Yes", null] },
  {
    name: "Read audit and consent logs",
    grants: ["Own actions", "Own actions", "Own actions", "Dept", null, "All"],
  },
];

const scopedGrants = ["Own actions", "Dept"];

function SelectField({
  id,
  label,
  items,
  value,
  defaultValue,
  onChange,
}: {
  id: string;
  label: string;
  items: Option[];
  value?: string;
  defaultValue?: string;
  onChange?: (value: string) => void;
}) {
  return (
    <Field>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <Select
        items={items}
        value={value}
        defaultValue={defaultValue}
        onValueChange={(next) => next && onChange?.(next)}
      >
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
  const [search, setSearch] = useState("");
  const [department, setDepartment] = useState("all");
  const [invited, setInvited] = useState(false);

  const visible = staffMembers.filter(
    (member) =>
      (department === "all" || member.department === department) &&
      member.name.toLowerCase().includes(search.toLowerCase()),
  );

  return (
    <AdminPortal>
      <PageHeader
        eyebrow="Staff accounts · 3 departments"
        title="Who can do what"
        description="Each officer gets one role. The role decides which tools they see and what they can approve."
        action={
          <a href="#add" className={buttonVariants({ size: "lg" })}>
            Add staff member
          </a>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Staff</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:max-w-xl">
            <Field>
              <FieldLabel htmlFor="staff-search">Search</FieldLabel>
              <Input
                id="staff-search"
                type="search"
                placeholder="Name or email"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </Field>
            <SelectField
              id="staff-department"
              label="Department"
              items={departments}
              value={department}
              onChange={setDepartment}
            />
          </div>
          <Table className="min-w-180">
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Department · office</TableHead>
                <TableHead>Role</TableHead>
                <TableHead>Two-step sign-in</TableHead>
                <TableHead>Last active</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {visible.map((member) => (
                <TableRow key={member.name}>
                  <TableCell className="text-foreground">{member.name}</TableCell>
                  <TableCell>{member.office}</TableCell>
                  <TableCell>{member.role}</TableCell>
                  <TableCell className={member.mfa ? "text-primary" : "text-destructive"}>
                    {member.mfa ? "On" : "Not set up"}
                  </TableCell>
                  <TableCell>{member.lastActive}</TableCell>
                  <TableCell>
                    <a href="#add">{member.mfa ? "Active · edit" : "Pending · resend"}</a>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader>
            <CardTitle>Roles and what they allow</CardTitle>
            <CardDescription>
              No one can approve their own policy change. Auditors can read everything but change
              nothing.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Table className="min-w-160">
              <TableHeader>
                <TableRow>
                  <TableHead>Permission</TableHead>
                  {roleColumns.map((role) => (
                    <TableHead key={role}>{role}</TableHead>
                  ))}
                </TableRow>
              </TableHeader>
              <TableBody>
                {permissions.map((permission) => (
                  <TableRow key={permission.name}>
                    <TableCell className="text-foreground">{permission.name}</TableCell>
                    {permission.grants.map((grant, index) => (
                      <TableCell
                        key={roleColumns[index]}
                        className={cn(
                          grant && !scopedGrants.includes(grant) && "font-semibold text-primary",
                          !grant && "text-muted-foreground",
                        )}
                      >
                        {grant ?? "—"}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card id="add" className="self-start">
          <CardHeader>
            <CardTitle>Add staff member</CardTitle>
            <CardDescription>
              Created in the government identity server. Two-step sign-in is required before first
              use.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <FieldGroup>
              <Field>
                <FieldLabel htmlFor="new-name">Full name</FieldLabel>
                <Input id="new-name" defaultValue="P. Kumar" />
              </Field>
              <Field>
                <FieldLabel htmlFor="new-email">Official email</FieldLabel>
                <Input id="new-email" type="email" defaultValue="p.kumar@immigration.gov.lk" />
                <FieldDescription>Must be a gov.lk address.</FieldDescription>
              </Field>
              <SelectField
                id="new-office"
                label="Department and office"
                items={offices}
                defaultValue="immigration-kandy"
              />
              <SelectField
                id="new-role"
                label="Role"
                items={roles}
                defaultValue="immigration-officer"
              />
            </FieldGroup>
          </CardContent>
          <CardFooter>
            {invited ? (
              <Alert>
                <AlertDescription>
                  Invitation sent. The account stays pending until two-step sign-in is set up.
                </AlertDescription>
              </Alert>
            ) : (
              <Button size="lg" onClick={() => setInvited(true)}>
                Send invitation
              </Button>
            )}
          </CardFooter>
        </Card>
      </div>
    </AdminPortal>
  );
}
