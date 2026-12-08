import { Link } from "react-router";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";
import { AuthIntro, AuthShell } from "@/views/login/auth-shell";
import { LoginBackdrop } from "@/views/login/login-backdrop";
import { usePageTitle } from "@/views/login/use-page-title";
import { SignInForm } from "@/views/login/sign-in-form";

/** Single sign-in page for citizens, government officers and partner businesses. */
export function LoginPage() {
  const { t } = useI18n();
  usePageTitle(t("login.cardTitle"));
  return (
    <AuthShell
      backdrop={<LoginBackdrop />}
      intro={
        <AuthIntro
          eyebrow={t("login.eyebrow")}
          title={t("login.heroTitle")}
          description={t("login.heroDescription")}
        >
          <dl className="mt-2 flex flex-col gap-1.5 border-t border-border/60 pt-4 text-[15px]">
            <dt className="text-[13px] font-medium text-muted-foreground">
              {t("login.servicesTitle")}
            </dt>
            <dd className="leading-relaxed text-foreground">{t("login.servicesList")}</dd>
          </dl>
        </AuthIntro>
      }
    >
      <Card className="gap-5 shadow-sm">
        {/* The page title already says "sign in" on phones. */}
        <CardHeader className="max-sm:hidden">
          <CardTitle className="text-xl">{t("login.cardTitle")}</CardTitle>
          <CardDescription className="text-[15px]">{t("login.cardDescription")}</CardDescription>
        </CardHeader>
        <CardContent>
          <SignInForm audiences={["citizen", "staff", "partner"]} />
        </CardContent>
        <CardFooter className="flex-col items-stretch gap-2.5 border-t border-border/60 pt-4 text-[13px] leading-relaxed text-muted-foreground">
          <p>
            {t("login.registerPrompt")}{" "}
            <Link
              to="/register"
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              {t("login.registerLink")}
            </Link>
          </p>
          <p>{t("login.privacyNote")}</p>
          <p className="text-xs">{t("login.authFootnote")}</p>
        </CardFooter>
      </Card>
    </AuthShell>
  );
}
