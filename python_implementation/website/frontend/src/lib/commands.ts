import type { IconName } from "../components/Icons";

export interface PageCommand {
  id: string;
  label: string;
  description: string;
  keywords: string;
  icon: IconName;
}

export const PAGE_COMMANDS: readonly PageCommand[] = [
  { id: "dashboard", label: "Dashboard", description: "Recorded accident counts, trends and map", keywords: "overview analytics charts states years hours severity map home", icon: "home" },
  { id: "predict", label: "Prediction", description: "Predict the reported severity category", keywords: "model predict severity form classify", icon: "activity" },
  { id: "assistant", label: "Assistant", description: "Ask questions answered from verified results", keywords: "chat ai bot n8n questions", icon: "message" },
  { id: "methodology", label: "Methodology", description: "Dataset, model metrics and limitations", keywords: "docs about data model metrics limits licence", icon: "book" },
];

export function filterCommands(query: string): PageCommand[] {
  const needle = query.trim().toLowerCase();
  if (needle === "") {
    return [...PAGE_COMMANDS];
  }
  return PAGE_COMMANDS.filter((command) =>
    `${command.label} ${command.description} ${command.keywords}`.toLowerCase().includes(needle),
  );
}
