import { API_URL } from "@/lib/api";

export default function ApiBanner() {
  if (API_URL) return null;
  return (
    <div className="banner" role="alert">
      API not configured: set <code>NEXT_PUBLIC_API_URL</code> (see <code>.env.example</code>). Calculations are disabled until it is set.
    </div>
  );
}
