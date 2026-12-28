// Todo lo que cambia con cada versión está aquí.
const REPO = 'https://github.com/arsdaemonia-design/kraken-media-server';
export const sitio = {
  version: '5.0.2.44.26',
  fecha: 'diciembre de 2026',
  repo: REPO,
  guia: `${REPO}/blob/main/GUIA_DE_USUARIO.md`,
  // Pon aquí `${REPO}/releases/latest` cuando subas el .dmg y los .apk de la versión actual.
  // Mientras sea null, "Descargar" lleva a la sección Instalar y no ofrece una descarga vieja.
  descargas: null,
  // Código de Ko-fi. Con null desaparecen el botón flotante y los enlaces de apoyo.
  kofi: 'I8J82DBPFP',
};
export const brazos = [
  ['musica', 'Música'], ['letras', 'Letras'], ['reproductor', 'Reproductor'], ['video', 'Video'],
  ['visual', 'Diseño'], ['mas', 'Y lo demás'], ['acceso', 'Acceso'], ['instalar', 'Instalar'], ['aviso', 'Contenido y derechos'],
];
