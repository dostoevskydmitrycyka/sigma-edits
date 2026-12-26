import { fetchCatalog, fetchNiches, REPO_URL } from "@/lib/github";
import { FeedClient } from "@/components/FeedClient";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const [catalog, nichesFile] = await Promise.all([fetchCatalog(), fetchNiches()]);
  return (
    <FeedClient
      initialCatalog={catalog}
      niches={nichesFile.niches}
      repoUrl={REPO_URL}
    />
  );
}
