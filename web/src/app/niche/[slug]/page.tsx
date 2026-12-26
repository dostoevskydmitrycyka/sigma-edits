import { notFound } from "next/navigation";
import { fetchCatalog, fetchNiches, REPO_URL } from "@/lib/github";
import { FeedClient } from "@/components/FeedClient";

export const dynamic = "force-dynamic";

export default async function NichePage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const [catalog, nichesFile] = await Promise.all([fetchCatalog(), fetchNiches()]);
  const exists = nichesFile.niches.some((n) => n.slug === slug);
  if (!exists) notFound();

  return (
    <FeedClient
      initialCatalog={catalog}
      niches={nichesFile.niches}
      repoUrl={REPO_URL}
      activeNicheSlug={slug}
    />
  );
}
