// Webbläsaren har sett inledningen (7.6, `k114.inledning`), så att proven möter menyn. start.spec.ts provar den första
// gången, med en tom webbläsare.
export const sedd = (port: number) => ({ cookies: [], origins: [
  { origin: `http://localhost:${port}`, localStorage: [{ name: "k114.inledning", value: "1" }] }] });
