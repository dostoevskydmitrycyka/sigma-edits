import { fetchNiches, hasWriteToken, REPO_URL } from "@/lib/github";
import { SettingsClient } from "@/components/SettingsClient";

export const dynamic = "force-dynamic";

export default async function SettingsPage() {
  const data = await fetchNiches();
  return <SettingsClient initialData={data} canWrite={hasWriteToken()} repoUrl={REPO_URL} />;
}
