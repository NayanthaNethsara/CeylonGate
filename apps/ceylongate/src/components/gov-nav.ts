import {
  Building2Icon,
  ClipboardCheckIcon,
  InboxIcon,
  LayoutGridIcon,
  ShieldCheckIcon,
  SlidersHorizontalIcon,
  TerminalSquareIcon,
  TrainFrontIcon,
  TreesIcon,
  UsersIcon,
} from "lucide-react";
import type { NavItem } from "@/components/portal-layout";

const TOOL_LINKS: Record<string, NavItem> = {
  my_work: { label: "My work", to: "/staff", icon: LayoutGridIcon },
  park_ops: { label: "Park & blocks", to: "/staff/park", icon: TreesIcon },
  command_box: { label: "Command Box", to: "/staff/command", icon: TerminalSquareIcon },
  permit_requests: { label: "Permit requests", to: "/staff/workbench", icon: InboxIcon },
  workbench: { label: "Workbench", to: "/staff/workbench", icon: ClipboardCheckIcon },
  capacity: { label: "Trains & capacity", to: "/staff/capacity", icon: TrainFrontIcon },
  partners: { label: "Partners", to: "/admin/partners", icon: Building2Icon },
  staff: { label: "Staff and roles", to: "/admin/staff", icon: UsersIcon },
  policies: { label: "Services and policies", to: "/admin/policies", icon: SlidersHorizontalIcon },
  oversight: { label: "Oversight", to: "/admin/oversight", icon: ShieldCheckIcon },
};

export function navFor(tools: string[]): NavItem[] {
  return tools.flatMap((tool) => (TOOL_LINKS[tool] ? [TOOL_LINKS[tool]] : []));
}
