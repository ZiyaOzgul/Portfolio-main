import { DataTexture, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, RGBAFormat, SRGBColorSpace } from "three";

// Woven cloth, drawn thread by thread in the browser instead of being downloaded.

const SPAN = 8; // texture coordinates 0..1 cover this many world units (see SPAN in art/avatar/kit.py)
const SIZE = 256;

/** Repeating noise, stretched along x or y. */
const noise = (stretchX, stretchY, seed) => {
  const nx = SIZE / stretchX;
  const ny = SIZE / stretchY;
  const value = (x, y) => {
    const s = Math.sin((x % nx) * 127.1 + (y % ny) * 311.7 + seed) * 43758.5453;
    return s - Math.floor(s);
  };
  return (x, y) => {
    const [px, py] = [x / stretchX, y / stretchY];
    const [ix, iy] = [Math.floor(px), Math.floor(py)];
    const [fx, fy] = [px - ix, py - iy].map((t) => t * t * (3 - 2 * t));
    const row = (j) => value(ix, j) * (1 - fx) + value(ix + 1, j) * fx;
    return row(iy) * (1 - fy) + row(iy + 1) * fy;
  };
};

const texture = (data, tile, anisotropy) => {
  const map = new DataTexture(data, SIZE, SIZE, RGBAFormat);
  map.wrapS = map.wrapT = RepeatWrapping;
  map.repeat.setScalar(SPAN / tile);
  map.magFilter = LinearFilter;
  map.minFilter = LinearMipmapLinearFilter;
  map.generateMipmaps = true;
  map.anisotropy = anisotropy;
  map.needsUpdate = true;
  return map;
};

/** Turns (x, y) => [height, brightness] into a colour texture and a normal map. */
const weave = (tile, relief, anisotropy, thread) => {
  const height = new Float32Array(SIZE * SIZE);
  const color = new Uint8Array(SIZE * SIZE * 4);
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const i = y * SIZE + x;
      const [h, light] = thread(x, y);
      height[i] = h;
      color.fill(Math.min(255, Math.max(0, light * 255)), i * 4, i * 4 + 3);
      color[i * 4 + 3] = 255;
    }
  }
  const bump = new Uint8Array(SIZE * SIZE * 4);
  const at = (x, y) => height[((y + SIZE) % SIZE) * SIZE + ((x + SIZE) % SIZE)];
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const dx = (at(x - 1, y) - at(x + 1, y)) * relief;
      const dy = (at(x, y - 1) - at(x, y + 1)) * relief;
      const l = Math.hypot(dx, dy, 1);
      bump.set([127.5 + (127.5 * dx) / l, 127.5 + (127.5 * dy) / l, 127.5 + 127.5 / l, 255], (y * SIZE + x) * 4);
    }
  }
  const map = texture(color, tile, anisotropy);
  map.colorSpace = SRGBColorSpace;
  return { map, normalMap: texture(bump, tile, anisotropy) };
};

/** Suit wool: fine diagonal twill of mottled yarn. */
export const wool = (anisotropy) => {
  const yarn = 8;
  const fibre = noise(2, 2, 1);
  const cloud = noise(16, 16, 8);
  const dye = noise(4, 8, 5);
  return weave(0.16, 1.1, anisotropy, (x, y) => {
    const ridge = 0.5 + 0.5 * Math.cos(((x + y) / yarn) * 2 * Math.PI);
    const twist = 0.5 + 0.5 * Math.cos(((x - 3 * y) / yarn) * 2 * Math.PI);
    const h = 0.6 * ridge + 0.2 * twist + 0.5 * fibre(x, y);
    return [h, 0.55 + 0.10 * ridge + 0.20 * fibre(x, y) + 0.22 * dye(x, y) + 0.05 * cloud(x, y)];
  });
};

/** Shirt cotton: fine plain weave. */
export const cotton = (anisotropy) => {
  const yarn = 16;
  const uneven = [noise(16, 64, 2), noise(64, 16, 4)];
  return weave(0.20, 0.7, anisotropy, (x, y) => {
    const over = (Math.floor(x / yarn) + Math.floor(y / yarn)) % 2;
    const [a, b] = [Math.sin(((x % yarn) / yarn) * Math.PI), Math.sin(((y % yarn) / yarn) * Math.PI)];
    const h = over ? a * (0.6 + 0.4 * b) : b * (0.6 + 0.4 * a);
    return [h, 0.90 + 0.06 * h + 0.04 * (over ? uneven[0](x, y) : uneven[1](x, y))];
  });
};
