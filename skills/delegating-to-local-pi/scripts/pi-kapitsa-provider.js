// Provider « kapitsa » pour pi, identique à celui que `kapitsa pi` écrit dans
// ~/.cache/kapitsa/agents/pi-kapitsa.js : lit la config dans l'environnement
// (KAPITSA_PI_BASE_URL, KAPITSA_PI_MODEL, KAPITSA_PI_CONTEXT, KAPITSA_API_KEY).
// Utilisé par pi-rpc.py via `pi -e <ce fichier>` quand on lance pi directement.
export default function (pi) {
  const env = process.env;
  if (!env.KAPITSA_PI_BASE_URL || !env.KAPITSA_PI_MODEL) return;
  let list = [{ id: env.KAPITSA_PI_MODEL, context: env.KAPITSA_PI_CONTEXT }];
  try {
    const all = JSON.parse(env.KAPITSA_PI_MODELS || "[]");
    if (Array.isArray(all) && all.length) list = all;
  } catch {}
  pi.registerProvider("kapitsa", {
    name: "Kapitsa",
    baseUrl: env.KAPITSA_PI_BASE_URL,
    api: "anthropic-messages",
    apiKey: "$KAPITSA_API_KEY",
    models: list.map((m) => {
      const context = Number(m.context) || 32768;
      return {
        id: m.id,
        name: m.id + " (Kapitsa)",
        reasoning: true,
        input: ["text", "image"],
        contextWindow: context,
        maxTokens: context,
        cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
        compat: { forceAdaptiveThinking: true, allowEmptySignature: true },
      };
    }),
  });
}
