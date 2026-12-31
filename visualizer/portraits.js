'use strict';

// Original heraldry. Only fixed paths and palette entries enter the markup.
const portrait = (() => {
  // Backdrop, shadow, metal, rim light, enamel, eyes.
  const palettes = [
    ['#172b39', '#234354', '#477c8a', '#a8d4d3', '#d7ac61', '#fff0aa'],
    ['#2e253a', '#433853', '#805d87', '#dfb2cf', '#85babf', '#a1f5ed'],
    ['#302529', '#512e34', '#a7534d', '#efb183', '#d6af70', '#fff2b7'],
    ['#1c273f', '#293b62', '#536e9e', '#a9c9ed', '#c69b65', '#fbd787'],
    ['#192f2e', '#274c46', '#4f8271', '#b6d3a9', '#e4ab73', '#fff2c5'],
    ['#302923', '#503e32', '#987047', '#edcb91', '#77acac', '#a6ffff'],
    ['#262739', '#3a3e59', '#797fa3', '#d1d6ee', '#c77d74', '#ffb994'],
    ['#302034', '#502f4d', '#905472', '#ecafad', '#d1a36c', '#ffdda4'],
    ['#1a2933', '#354251', '#778793', '#d5e0de', '#65b6b1', '#86fff2'],
    ['#202c38', '#2e4360', '#446b89', '#93c6df', '#bc7a77', '#ffb9a1'],
  ];
  // One side of each headdress and its bevel, reflected around the face.
  const crests = [
    ['M21 30 9 23 5 6 14 16 25 19Z', 'M5 6 14 16 25 19 17 22Z'],
    ['M32 19 18 25 11 5 25 14 32 2Z', 'M11 5 25 14 32 2 32 12 24 18Z'],
    ['M19 35 6 26 12 26 2 15 11 17 5 7 23 18Z', 'M5 7 23 18 19 23 11 17Z'],
    ['M28 23 15 16 19 7 32 1 32 19Z', 'M15 16 19 7 32 1 25 11Z'],
    ['M20 37 9 32 7 16 16 9 23 20Z', 'M7 16 16 9 14 21 9 32Z'],
    ['M26 24 12 21 6 12 15 15 17 2 22 13 30 16Z', 'M17 2 22 13 30 16 23 18Z'],
    ['M23 27 8 29 3 22 12 21 17 10 24 8Z', 'M3 22 12 21 17 10 19 20Z'],
    ['M32 4 15 10 5 33 19 48 32 20Z', 'M32 4 15 10 5 33 19 17Z'],
  ];
  const brows = [
    'M13 27 21 18 32 24 32 32Z',
    'M11 22 23 25 32 18 32 32 17 28Z',
    'M14 28 21 21 32 21 32 32 24 28Z',
    'M10 18 24 24 32 23 32 32 18 29Z',
  ];
  const masks = [
    'M16 33 26 39 32 34 32 56 20 48Z',
    'M14 32 21 39 32 36 32 51 17 46Z',
    'M15 34 23 38 32 33 32 53 26 48 17 50Z',
    'M15 31 21 37 28 40 32 38 32 55 23 49 15 48Z',
  ];
  const path = (fill, d) => '<path fill="' + fill + '" d="' + d + '"/>';
  const ink = '#101620';
  return function portrait(id) {
    let seed = 2166136261;
    for (const ch of String(id)) seed = Math.imul(seed ^ ch.codePointAt(0), 16777619);
    seed = (seed ^ (seed >>> 16)) >>> 0;
    const [bg, shade, metal, light, trim, glow] = palettes[seed % palettes.length];
    const [crest, edge] = crests[(seed >>> 8) % crests.length];
    const brow = brows[(seed >>> 12) % brows.length];
    const mask = masks[(seed >>> 16) % masks.length];
    const side = (right) => {
      const face = right ? shade : metal;
      const rim = right ? metal : light;
      return (right ? '<g transform="translate(64 0) scale(-1 1)">' : '<g>') +
        path(face, 'M0 64 5 54 21 46 32 57 32 64Z') +
        path(rim, 'M5 54 21 46 24 49 8 56 0 64Z') +
        path(ink, 'M13 54 21 50 32 57 32 64Z') +
        path(seed & 32 ? trim : face, crest) +
        path(seed & 32 ? rim : trim, edge) +
        path(ink, 'M32 9 18 15 12 28 17 47 32 58Z') +
        path(face, 'M32 9 19 15 13 27 32 30Z') +
        path(rim, 'M32 9 19 15 13 27 23 17Z') +
        path(seed & 64 ? trim : rim, brow) +
        path(glow, 'M18 30 29 33 28 36 22 34Z') +
        path(face, mask) +
        path(rim, 'M16 34 23 39 25 46 20 42Z') +
        path(ink, 'M27 41 30 42 30 49 28 47Z') +
        '</g>';
    };
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" aria-hidden="true" focusable="false">' +
      path(bg, 'M0 0H64V64H0Z') + side(false) + side(true) +
      path(trim, 'M32 12 36 21 32 38 28 21Z') +
      path(light, 'M32 12 32 29 28 21Z') +
      path(glow, seed & 128 ? 'M32 16 34 21 32 24 30 21Z' : 'M29 20H35V23H29Z') +
      '</svg>';
  };
})();
