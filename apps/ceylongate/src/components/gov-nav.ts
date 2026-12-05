import type { NavItem } from "@/components/portal-layout";

const TOOL_LINKS: Record<string, NavItem> = {
  my_work: { label: "My work", to: "/staff" },
  park_ops: { label: "Park & blocks", to: "/staff/park" },
  command_box: { label: "Command Box", to: "/staff/command" },
  permit_requests: { label: "Permit requests", to: "/staff/workbench" },
  workbench: { label: "Workbench", to: "/staff/workbench" },
  capacity: { label: "Trains & capacity", to: "/staff/capacity" },
  partners: { label: "Partners", to: "/admin/partners" },
  staff: { label: "Staff and roles", to: "/admin/staff" },
  policies: { label: "Services and policies", to: "/admin/policies" },
  oversight: { label: "Oversight", to: "/admin/oversight" },
};

export function navFor(tools: string[]): NavItem[] {
  return tools.flatMap((tool) => (TOOL_LINKS[tool] ? [TOOL_LINKS[tool]] : []));
}
