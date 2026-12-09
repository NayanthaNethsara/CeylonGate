import { Link } from "react-router";
import { ArrowRightIcon, SparklesIcon, TrainFrontIcon, TreesIcon } from "lucide-react";
import { Eyebrow, PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { useCitizenParkStatus } from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

type ServiceCardConfig = {
  id: "railways" | "wildlife";
  to: string;
  departmentKey: TranslationKey;
  titleKey: TranslationKey;
  summaryKey: TranslationKey;
  icon: typeof TrainFrontIcon;
};

const DEPARTMENTS: ServiceCardConfig[] = [
  {
    id: "railways",
    to: "/citizen/services/railways",
    departmentKey: "services.railways.department",
    titleKey: "services.railways.title",
    summaryKey: "services.railways.summary",
    icon: TrainFrontIcon,
  },
  {
    id: "wildlife",
    to: "/citizen/services/wildlife",
    departmentKey: "services.wildlife.department",
    titleKey: "services.wildlife.title",
    summaryKey: "services.wildlife.summary",
    icon: TreesIcon,
  },
];

export function ServicesPage() {
  const { t, formatStatus } = useI18n();
  const parkStatus = useCitizenParkStatus();
  const hasClosures = (parkStatus.data ?? []).some((block) => block.status === "closed");

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-6 px-4 py-5 sm:px-6 lg:px-8"
      >
        <PageHeader
          eyebrow={t("services.eyebrow")}
          title={t("services.title")}
          description={t("services.description")}
        />

        <div className="grid gap-4 md:grid-cols-2">
          {DEPARTMENTS.map((dept) => {
            const Icon = dept.icon;
            const showClosureBadge = dept.id === "wildlife" && hasClosures;
            return (
              <Card key={dept.id} className="flex flex-col justify-between">
                <CardHeader className="gap-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="flex size-8 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
                        <Icon className="size-4" aria-hidden="true" />
                      </span>
                      <Eyebrow>{t(dept.departmentKey)}</Eyebrow>
                    </div>
                    <Badge variant={showClosureBadge ? "destructive" : "secondary"}>
                      {showClosureBadge ? formatStatus("closed") : t("services.availableStatus")}
                    </Badge>
                  </div>
                  <CardTitle className="text-lg">{t(dept.titleKey)}</CardTitle>
                  <CardDescription>{t(dept.summaryKey)}</CardDescription>
                </CardHeader>
                <CardFooter className="justify-between border-t border-border/50 pt-4">
                  <Badge variant="outline">{t("common.lkrZeroFee")}</Badge>
                  <Link to={dept.to} className={buttonVariants({ size: "sm" })}>
                    {t("services.openService")}
                    <ArrowRightIcon aria-hidden="true" />
                  </Link>
                </CardFooter>
              </Card>
            );
          })}
        </div>

        <Card className="bg-muted/30">
          <CardContent className="flex flex-wrap items-center justify-between gap-4 py-4">
            <div className="flex min-w-60 flex-1 items-start gap-3">
              <span className="flex size-8 shrink-0 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
                <SparklesIcon className="size-4" aria-hidden="true" />
              </span>
              <div className="flex flex-col gap-0.5">
                <span className="text-sm font-semibold text-foreground">
                  {t("services.assistantCalloutTitle")}
                </span>
                <span className="text-xs text-muted-foreground">
                  {t("services.assistantCalloutBody")}
                </span>
              </div>
            </div>
            <Link
              to="/citizen/assistant"
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              {t("services.openAssistant")}
            </Link>
          </CardContent>
        </Card>
      </main>
    </CitizenLayout>
  );
}
