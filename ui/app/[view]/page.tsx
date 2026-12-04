import { Workbench } from "@/components/workbench";
import { views, type View } from "@/lib/workbench";
export function generateStaticParams() {
  return views.filter((view) => view !== "overview").map((view) => ({ view }));
}
export default async function Page({
  params,
}: {
  params: Promise<{ view: View }>;
}) {
  return <Workbench view={(await params).view} />;
}
