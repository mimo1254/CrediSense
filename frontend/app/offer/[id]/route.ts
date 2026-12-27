// Le token reste dans le cookie httpOnly : le serveur Next relaie le PDF.
import { api, currentRole } from "@/lib/api";

export async function GET(_: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(id)) return new Response(null, { status: 404 });
  const base = (await currentRole()) === "client" ? "/client/applications" : "/dossiers";
  const response = await api(`${base}/${id}/offer.pdf`);
  if (!response.ok) return new Response("Offre indisponible.", { status: response.status });
  return new Response(response.body, {
    headers: {
      "Content-Type": "application/pdf",
      "Content-Disposition": `attachment; filename="offre-${id}.pdf"`,
      "Cache-Control": "no-store",
    },
  });
}
