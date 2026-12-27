import type { Placement } from "../../types";

/** One piece in the editor: a stable uid (survives undo and re-nesting), its placement and the lock flag. */
export interface Item {
  uid: number;
  p: Placement;
  locked: boolean;
}
/** One undo step: the pieces on the cloth and the pieces the user deleted (restorable). */
export interface Snap {
  items: Item[];
  removed: Item[];
}
