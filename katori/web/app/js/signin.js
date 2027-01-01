// The door: the shared accounts module in Katori's own frame.
import { h, clear } from "./ui.js";
import { state } from "./state.js";
import { accounts } from "./accounts.js";

export const acc = accounts({ app: "Katori", header: "X-Katori", removes: "its sessions and its agents' keys" });

const frame = (...kids) => h("div.auth-wrap", h("div.auth-card", kids));

export async function signIn(appRoot, wanted = "", onDone) {
  const box = h("div");
  const title = h("h1", "Katori");
  const { first } = await acc.signIn(box, {
    wanted,
    done: async () => {
      state.me = null;
      if (onDone) await onDone();
    },
  });
  if (first) title.textContent = "Make your account";
  clear(appRoot).append(
    frame(
      h("div.auth-head",
        h("img", { src: "/app/icon.svg", alt: "" }),
        title,
        h("p", "Snap the plate, see what's left."),
      ),
      box,
    )
  );
}

export function noAccess(appRoot, signOut) {
  const box = h("div");
  acc.noAccess(box, state.me, signOut);
  clear(appRoot).append(
    frame(
      h("div.auth-head",
        h("img", { src: "/app/icon.svg", alt: "" }),
        h("h1", "Katori"),
      ),
      box,
    )
  );
}
