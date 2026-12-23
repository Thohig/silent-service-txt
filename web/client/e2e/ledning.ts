// En ledning mellan sidan och servern som provet kan klippa eller frysa (mobil.spec.ts): en telefon som tappar nätet, och
// en vars förbindelse dött utan att någon sagt det.
import net from "node:net";

export class Ledning {
  private par = new Set<{ sida: net.Socket; server: net.Socket }>();
  private bruten = false;
  private srv: net.Server;
  port = 0;

  constructor(till: number) {
    this.srv = net.createServer((sida) => {
      if (this.bruten) {
        sida.destroy();
        return;
      }
      const server = net.connect(till, "127.0.0.1");
      const p = { sida, server };
      this.par.add(p);
      sida.pipe(server);
      server.pipe(sida);
      for (const [a, b] of [[sida, server], [server, sida]] as const) {
        a.on("error", () => {});
        a.on("close", () => { b.destroy(); this.par.delete(p); });
      }
    });
  }

  async oppna(): Promise<void> {
    await new Promise<void>((r) => this.srv.listen(0, "127.0.0.1", r));
    this.port = (this.srv.address() as net.AddressInfo).port;
  }

  /** Allt bryts, och inget nytt kommer fram förrän laga(). */
  bryt(): void {
    this.bruten = true;
    for (const p of this.par) p.sida.destroy();
  }

  laga(): void {
    this.bruten = false;
  }

  /** De förbindelser som finns tystnar åt båda hållen utan att stängas; nya går fram. */
  frys(): void {
    for (const { sida, server } of this.par) {
      sida.unpipe(server);
      server.unpipe(sida);
      sida.pause();
      server.pause();
    }
  }

  stang(): void {
    this.bryt();
    this.srv.close();
  }
}
