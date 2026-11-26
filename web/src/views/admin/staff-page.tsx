import { useState } from "react";
import { Field } from "@/components/field";
import { Eyebrow, Note, PageIntro } from "@/components/typography";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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

const departments = [
  { value: "all", label: "All departments" },
  { value: "wildlife", label: "Wildlife Conservation" },
  { value: "immigration", label: "Immigration and Emigration" },
  { value: "railways", label: "Sri Lanka Railways" },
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
  defaultValue,
}: {
  id: string;
  label: string;
  items: { value: string; label: string }[];
  defaultValue: string;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Select items={items} defaultValue={defaultValue}>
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
    </div>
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
      <PageIntro
        eyebrow="Staff accounts · 3 departments"
        title="Who can do what"
        description="Each officer gets one role. The role decides which tools they see and what they can approve."
        action={
          <a href="#add" className={buttonVariants()}>
            Add staff member
          </a>
        }
      />

      <section aria-label="Staff" className="flex flex-col gap-4">
        <div className="flex flex-wrap gap-4">
          <div className="flex w-full max-w-xs flex-col gap-1.5">
            <Label htmlFor="staff-search">Search</Label>
            <Input
              id="staff-search"
              type="search"
              placeholder="Name or email"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
          <div className="flex w-full max-w-xs flex-col gap-1.5">
            <Label htmlFor="staff-department">Department</Label>
            <Select
              items={departments}
              value={department}
              onValueChange={(value) => setDepartment(value ?? "all")}
            >
              <SelectTrigger id="staff-department" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {departments.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <Table className="min-w-[760px]">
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
      </section>

      <div className="flex flex-wrap gap-10">
        <section
          aria-label="Roles and permissions"
          className="flex min-w-0 flex-[3_1_520px] flex-col gap-2.5"
        >
          <Eyebrow>Roles and what they allow</Eyebrow>
          <Table className="min-w-[640px]">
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
          <Note>
            No one can approve their own policy change. Auditors can read everything but change
            nothing.
          </Note>
        </section>

        <section
          id="add"
          aria-label="Add staff member"
          className="flex min-w-0 flex-[2_1_300px] flex-col gap-4"
        >
          <Eyebrow>Add staff member</Eyebrow>
          <Field id="new-name" label="Full name" defaultValue="P. Kumar" />
          <Field
            id="new-email"
            label="Official email"
            type="email"
            defaultValue="p.kumar@immigration.gov.lk"
          />
          <SelectField
            id="new-office"
            label="Department and office"
            defaultValue="immigration-kandy"
            items={[
              { value: "immigration-kandy", label: "Immigration · Kandy" },
              { value: "immigration-battaramulla", label: "Immigration · Battaramulla" },
              { value: "wildlife-yala", label: "Wildlife · Yala" },
              { value: "railways-kandy", label: "Railways · Kandy" },
            ]}
          />
          <SelectField
            id="new-role"
            label="Role"
            defaultValue="immigration-officer"
            items={[
              { value: "immigration-officer", label: "Immigration officer" },
              { value: "wildlife-warden", label: "Wildlife warden" },
              { value: "railways-supervisor", label: "Railways supervisor" },
              { value: "dept-admin", label: "Department admin" },
              { value: "auditor", label: "Auditor" },
            ]}
          />
          {invited ? (
            <p role="status" className="text-[15px] font-semibold text-primary">
              Invitation sent. The account stays pending until two-step sign-in is set up.
            </p>
          ) : (
            <Button className="self-start" onClick={() => setInvited(true)}>
              Send invitation
            </Button>
          )}
          <Note>
            The account is created in the government identity server. Two-step sign-in is required
            before first use.
          </Note>
        </section>
      </div>
    </AdminPortal>
  );
}
