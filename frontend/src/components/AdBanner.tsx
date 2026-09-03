import { useEffect, useState } from "react";
import { fetchMe } from "../lib/api";
import type { UserMe } from "../lib/types";

const AD_CLIENT: string = (import.meta.env.VITE_AD_CLIENT as string | undefined) || "";

export default function AdBanner() {
  const [me, setMe] = useState<UserMe | null>(null);

  useEffect(() => {
    if (!AD_CLIENT) return;
    fetchMe()
      .then(setMe)
      .catch(() => setMe(null));
  }, []);

  if (!AD_CLIENT || me?.is_premium) return null;

  return (
    <div className="mx-auto mt-6 max-w-6xl overflow-hidden rounded-2xl border border-slate-800 bg-slate-900">
      <div className="px-4 py-2 text-center text-[10px] uppercase tracking-widest text-slate-600">
        Publicidad
      </div>
      <div className="flex min-h-[90px] items-center justify-center px-4 pb-4">
        <div
          className="w-full text-center"
          dangerouslySetInnerHTML={{
            __html: `
              <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"></script>
              <ins class="adsbygoogle"
                   style="display:block; min-height:90px"
                   data-ad-client="${AD_CLIENT}"
                   data-ad-slot="${(import.meta.env.VITE_AD_SLOT as string) || ""}"
                   data-ad-format="auto"
                   data-full-width-responsive="true"></ins>
              <script>(adsbygoogle = window.adsbygoogle || []).push({});</script>
            `,
          }}
        />
      </div>
      <p className="pb-3 text-center text-xs text-slate-500">
        <a href="/suscripcion" className="text-indigo-400 hover:underline">
          Quita la publicidad con Premium
        </a>
      </p>
    </div>
  );
}
