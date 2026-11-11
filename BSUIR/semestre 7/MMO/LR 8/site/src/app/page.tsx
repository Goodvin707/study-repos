import { LabReport } from "@/components/lab-report";
import { loadLab } from "@/lib/load-lab";

export const dynamic = "force-dynamic";

export default function HomePage() {
  const lab = loadLab();
  return <LabReport part1={lab.part1} part2={lab.part2} narrative={lab.narrative} />;
}
