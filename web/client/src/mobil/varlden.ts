// Världskartan på telefonen (MV3): samma blad som ombord på datorn (V3). Ett tryck på ett hav väljer det. Kartan är den
// smala, med antalet båtar på bladet och namnen i texten bredvid: datorns text blir för liten på en telefon.
import { Varldskarta } from "../vyer/varldskarta";

export class Varldsflik extends Varldskarta {
  constructor(nu?: () => number) {
    super(nu);
    this.el.classList.add("flik");
    this.blad.smal = true;
    this.fot.remove();
  }
}
