import { useQuery } from "@tanstack/react-query";
import { Building2Icon, CheckIcon, ShieldCheckIcon, XIcon } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchAccess } from "@/lib/api";
import { partnerName, useToken } from "@/lib/session";

const CAN = [
  "Train timetables, live delays, cancellations and platforms",
  "Park and block status, gate times and closures",
  "Government change events for trains and parks",
];

const CANNOT = [
  "Book train seats or safari permits",
  "See passports, NIC numbers or any traveller data",
  "Apply for ETAs or talk to the government agent",
];

export function AccessPage() {
  const token = useToken();
  const access = useQuery({ queryKey: ["access", token], queryFn: () => fetchAccess(token!) });

  return (
    <>
      <PageHeader
        title="Access"
        description="What the government approved Uber to do through CeylonGate, and who books rides through Uber."
      />
      {access.error && (
        <Alert variant="destructive">
          <AlertDescription>{access.error.message}</AlertDescription>
        </Alert>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        <Card size="sm">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheckIcon className="size-4 text-success" aria-hidden="true" />
              Approved scopes
            </CardTitle>
            <CardDescription>
              Agent client <span className="font-mono">{access.data?.client_id ?? "…"}</span>
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {access.data?.scopes.map((scope) => (
              <Badge key={scope} variant="outline" className="font-mono">
                {scope}
              </Badge>
            ))}
          </CardContent>
        </Card>
        <Card size="sm">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Building2Icon className="size-4" aria-hidden="true" />
              Partners booking through Uber
            </CardTitle>
            <CardDescription>
              Hotels with an Uber partner key. This hop is company to company; the government is not
              involved.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {access.data?.partners.length ? (
              access.data.partners.map((partner) => (
                <Badge key={partner} variant="secondary">
                  {partnerName(partner)}
                </Badge>
              ))
            ) : (
              <span className="text-xs text-muted-foreground">None</span>
            )}
          </CardContent>
        </Card>
        <Card size="sm">
          <CardHeader>
            <CardTitle className="text-base">Uber can</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-2 text-sm">
              {CAN.map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <CheckIcon className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
                  {item}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
        <Card size="sm">
          <CardHeader>
            <CardTitle className="text-base">Uber cannot</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-2 text-sm">
              {CANNOT.map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <XIcon className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden="true" />
                  {item}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>
      <p className="text-xs text-muted-foreground">
        Every call is checked, rate-limited, metered and written to the government audit chain. To
        see a refusal, open a ride and press &quot;Try to book&quot;.
      </p>
    </>
  );
}
