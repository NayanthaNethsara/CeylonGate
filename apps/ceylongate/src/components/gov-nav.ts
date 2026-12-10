import {
  Building2Icon,
  ClipboardCheckIcon,
  HistoryIcon,
  InboxIcon,
  LayoutGridIcon,
  MessagesSquareIcon,
  ShieldCheckIcon,
  SlidersHorizontalIcon,
  TrainFrontIcon,
  TreesIcon,
  UserCheckIcon,
  UsersIcon,
  type LucideIcon,
} from "lucide-react";
import type { NavItem } from "@/components/portal-layout";
import type { TranslationKey } from "@/lib/i18n/types";

type ToolNavEntry = {
  labelKey: TranslationKey;
  fallbackLabel: string;
  to: string;
  icon: LucideIcon;
};

const TOOL_LINKS: Record<string, ToolNavEntry> = {
  my_work: {
    labelKey: "staff.nav.my_work",
    fallbackLabel: "My work",
    to: "/staff",
    icon: LayoutGridIcon,
  },
  park_ops: {
    labelKey: "staff.nav.park_ops",
    fallbackLabel: "Park & blocks",
    to: "/staff/park",
    icon: TreesIcon,
  },
  command_box: {
    labelKey: "staff.nav.command_box",
    fallbackLabel: "Field updates",
    to: "/staff/updates",
    icon: MessagesSquareIcon,
  },
  permit_requests: {
    labelKey: "staff.nav.permit_requests",
    fallbackLabel: "Permit requests",
    to: "/staff/workbench",
    icon: InboxIcon,
  },
  workbench: {
    labelKey: "staff.nav.workbench",
    fallbackLabel: "Workbench",
    to: "/staff/workbench",
    icon: ClipboardCheckIcon,
  },
  capacity: {
    labelKey: "staff.nav.capacity",
    fallbackLabel: "Trains & capacity",
    to: "/staff/capacity",
    icon: TrainFrontIcon,
  },
  partners: {
    labelKey: "staff.nav.partners",
    fallbackLabel: "Partners",
    to: "/admin/partners",
    icon: Building2Icon,
  },
  staff: {
    labelKey: "staff.nav.staff",
    fallbackLabel: "Staff and roles",
    to: "/admin/staff",
    icon: UsersIcon,
  },
  policies: {
    labelKey: "staff.nav.policies",
    fallbackLabel: "Services and policies",
    to: "/admin/policies",
    icon: SlidersHorizontalIcon,
  },
  oversight: {
    labelKey: "staff.nav.oversight",
    fallbackLabel: "Oversight",
    to: "/admin/oversight",
    icon: ShieldCheckIcon,
  },
  my_activity: {
    labelKey: "staff.nav.my_activity",
    fallbackLabel: "My activity",
    to: "/staff/activity",
    icon: HistoryIcon,
  },
  assist_citizen: {
    labelKey: "staff.nav.assist_citizen",
    fallbackLabel: "Assist a citizen",
    to: "/staff/assist",
    icon: UserCheckIcon,
  },
};

export function navFor(tools: string[], t?: (key: TranslationKey) => string): NavItem[] {
  return tools.flatMap((tool) => {
    const entry = TOOL_LINKS[tool];
    if (!entry) return [];
    return [
      {
        label: t ? t(entry.labelKey) : entry.fallbackLabel,
        to: entry.to,
        icon: entry.icon,
      },
    ];
  });
}
