import { BufferAttribute, BufferGeometry, Color, DoubleSide, Mesh, ShaderMaterial, Sphere, Vector2, Vector3 } from "three";

// Hair, beard and brows. The model carries guide lines (groom_bytes in art/avatar/build_avatar.py);
// here every guide becomes a lock of single hairs: ribbons a pixel or two wide that turn to the camera.

const HEADER = 9;
const POINT = 5;
const PASSES = 4; // the faces are ordered so that the first quarter is an even sample of all hairs

/** Small seeded generator, so the hair looks the same on every visit. */
const random = (seed) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const readGuides = (buffer) => {
  const raw = new Int16Array(buffer, 0, buffer.byteLength >> 1);
  const guides = [];
  for (let at = 0; at + HEADER < raw.length && raw[at] > 1; ) {
    const [count, hairs, r0, r1, width, shade, x, y, z] = raw.subarray(at, at + HEADER);
    guides.push({
      count, hairs, r0: r0 / 1e4, r1: r1 / 1e4, width: width / 1e6, shade: shade / 1e3,
      out: [x / 1e4, y / 1e4, z / 1e4],
      points: raw.subarray(at + HEADER, at + HEADER + count * POINT),
    });
    at += HEADER + count * POINT;
  }
  return guides;
};

const unit = (v) => {
  const l = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / l, v[1] / l, v[2] / l];
};
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const without = (a, b) => a.map((v, i) => v - b[i] * dot(a, b));

/** Direction, two sideways axes and light of a guide at each of its points. */
const frames = ({ count, points, out }) => {
  const at = (i, k) => points[i * POINT + k] / 1e4;
  const list = [];
  let side = null;
  for (let i = 0; i < count; i++) {
    const a = Math.max(0, i - 1);
    const b = Math.min(count - 1, i + 1);
    const along = unit([0, 1, 2].map((k) => at(b, k) - at(a, k)));
    let raw = without(side ?? cross(along, out), along);
    if (Math.hypot(...raw) < 0.05) raw = without([0.36, 0.48, 0.8], along);
    side = unit(raw);
    list.push({
      p: [at(i, 0), at(i, 1), at(i, 2)], along, side, up: cross(along, side),
      normal: unit(out.map((v, k) => v - 0.8 * along[k] * dot(out, along))), open: at(i, 3), lit: at(i, 4),
    });
  }
  return list;
};

const buildGeometry = (guides, share) => {
  const rnd = random(11);
  const locks = guides.map((g) => ({ g, hairs: Math.max(1, Math.floor(g.hairs * share + rnd())) }));
  const vertices = locks.reduce((n, { g, hairs }) => n + hairs * g.count * 2, 0);
  const faces = locks.reduce((n, { g, hairs }) => n + hairs * (g.count - 1) * 2, 0);
  const position = new Float32Array(vertices * 3);
  const along = new Int8Array(vertices * 4); // direction of the hair; the sign says which edge of the ribbon this is, the rest is random
  const normal = new Int8Array(vertices * 4); // away from the skin; the fourth byte only keeps the data aligned
  const look = new Uint8Array(vertices * 4); // position along the hair, tone, open sky, main light
  const width = new Float32Array(vertices);
  const index = new Uint32Array(faces * 3);
  const thicker = share ** -0.6; // fewer hairs cover the same area
  let v = 0;
  const ribbons = Array.from({ length: PASSES }, () => []);
  let hair = 0;

  for (const { g, hairs } of locks) {
    const frame = frames(g);
    for (let h = 0; h < hairs; h++) {
      const angle = rnd() * 6.2832;
      const loose = rnd() < 0.14 ? 2.2 : 1; // a few hairs leave the lock
      const reach = Math.sqrt(rnd());
      const cos = Math.cos(angle);
      const sin = Math.sin(angle);
      const end = 0.74 + 0.26 * rnd();
      const wave = [rnd() * 6.28, rnd() * 6.28, 2.5 + rnd() * 4];
      const frizz = g.r0 * (0.15 + 0.35 * rnd()) * loose;
      const tone = g.shade * (0.75 + 0.5 * rnd());
      const seed = 30 + 97 * rnd();
      const ribbon = ribbons[hair++ % PASSES];
      const thick = g.width * thicker * (0.75 + 0.5 * rnd());
      for (let i = 0; i < g.count; i++) {
        const u = i / (g.count - 1);
        const s = u * end * (g.count - 1);
        const j = Math.min(g.count - 2, Math.floor(s));
        const m = s - j;
        const [a, b] = [frame[j], frame[j + 1]];
        const spread = (g.r0 + (g.r1 - g.r0) * u ** 0.8) * reach * (1 + (loose - 1) * u);
        const x = cos * spread + frizz * u * Math.sin(wave[0] + wave[2] * u);
        const y = sin * spread + frizz * u * Math.sin(wave[1] + wave[2] * u);
        const near = m < 0.5 ? a : b;
        // Hairs on the outside of the lock see more light than those inside it
        const facing = (near.side[0] * cos + near.up[0] * sin) * near.normal[0]
          + (near.side[1] * cos + near.up[1] * sin) * near.normal[1]
          + (near.side[2] * cos + near.up[2] * sin) * near.normal[2];
        const depth = 0.82 + 0.38 * facing * reach;
        for (let e = 0; e < 2; e++) {
          for (let k = 0; k < 3; k++) {
            const side = a.side[k] + (b.side[k] - a.side[k]) * m;
            const up = a.up[k] + (b.up[k] - a.up[k]) * m;
            position[v * 3 + k] = a.p[k] + (b.p[k] - a.p[k]) * m + side * x + up * y;
            along[v * 4 + k] = 127 * (a.along[k] + (b.along[k] - a.along[k]) * m);
            normal[v * 4 + k] = 100 * (near.normal[k] + 0.5 * reach * (side * cos + up * sin)) / (1 + 0.5 * reach);
          }
          along[v * 4 + 3] = e ? seed : -seed;
          look[v * 4] = u * 255;
          look[v * 4 + 1] = Math.min(255, tone * 128);
          look[v * 4 + 2] = 255 * Math.min(1, Math.max(0, (a.open + (b.open - a.open) * m) * depth));
          look[v * 4 + 3] = 255 * Math.min(1, Math.max(0, (a.lit + (b.lit - a.lit) * m) * depth));
          width[v] = thick;
          v++;
        }
        if (i > 0) {
          ribbon.push(v);
        }
      }
    }
  }

  let f = 0;
  for (const end of ribbons.flat()) {
    index.set([end - 4, end - 3, end - 2, end - 3, end - 1, end - 2], f);
    f += 6;
  }

  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(position, 3));
  geometry.setAttribute("along", new BufferAttribute(along, 4, true));
  geometry.setAttribute("normal", new BufferAttribute(normal, 4, true));
  geometry.setAttribute("look", new BufferAttribute(look, 4, true));
  geometry.setAttribute("width", new BufferAttribute(width, 1));
  geometry.setIndex(new BufferAttribute(index, 1));
  geometry.boundingSphere = new Sphere(new Vector3(0, 1.2, 0.2), 2.2);
  return geometry;
};

const RIBBON = /* glsl */ `
  attribute vec4 along;
  attribute float width;
  uniform vec2 resolution;
  uniform float thickest; // widening for the shadow, whose picture is coarse

  vec4 ribbon(float u) {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    vec3 dir = normalize(mat3(modelViewMatrix) * along.xyz);
    vec3 eye = isOrthographic ? vec3(0.0, 0.0, 1.0) : normalize(-mv.xyz);
    vec3 side = normalize(cross(dir, eye) + vec3(1e-5, 0.0, 0.0));
    float pixel = (isOrthographic ? 1.0 : -mv.z) * 2.0 / (projectionMatrix[1][1] * resolution.y);
    float taper = (0.75 + 0.25 * smoothstep(0.0, 0.15, u)) * (1.0 - 0.8 * smoothstep(0.45, 1.0, u));
    mv.xyz += side * sign(along.w) * max(width * taper * thickest, pixel * 0.28);
    return mv;
  }
`;

const strandMaterial = (lights) =>
  new ShaderMaterial({
    side: DoubleSide,
    uniforms: {
      resolution: { value: new Vector2(1000, 1000) },
      thickest: { value: 1 },
      lightDir: { value: lights.map(({ position }) => new Vector3(...position).normalize()) },
      lightColor: { value: lights.map(({ color, intensity }) => new Color(color).multiplyScalar(intensity / Math.PI)) },
    },
    vertexShader: /* glsl */ `
      ${RIBBON}
      attribute vec4 look;
      varying vec3 vAlong, vNormal, vEye;
      varying vec4 vLook;
      varying float vSeed;
      void main() {
        vec4 mv = ribbon(look.x);
        vAlong = mat3(modelMatrix) * along.xyz;
        vNormal = mat3(modelMatrix) * normal.xyz;
        vEye = cameraPosition - (modelMatrix * vec4(position, 1.0)).xyz;
        vLook = look;
        vSeed = (abs(along.w) - 0.24) / 0.76;
        gl_Position = projectionMatrix * mv;
      }
    `,
    fragmentShader: /* glsl */ `
      #define LIGHTS ${lights.length}
      uniform vec3 lightDir[LIGHTS];
      uniform vec3 lightColor[LIGHTS];
      varying vec3 vAlong, vNormal, vEye;
      varying vec4 vLook;
      varying float vSeed;

      // Brightness of a thin fibre: strongest where the light meets it at a right angle
      float glint(vec3 t, vec3 h, float power) {
        float c = dot(t, h);
        return pow(sqrt(max(0.0, 1.0 - c * c)), power);
      }

      void main() {
        vec3 t = normalize(vAlong), n = normalize(vNormal), v = normalize(vEye);
        float tone = vLook.y * 2.0, open = vLook.z, lit = vLook.w;
        // Near-black brown at the root, a little lighter and warmer towards the tip
        vec3 base = mix(vec3(0.0100, 0.0082, 0.0080), vec3(0.0300, 0.0225, 0.0190), smoothstep(0.0, 1.0, vLook.x)) * tone;
        float jitter = (vSeed - 0.5) * 0.22;
        float gloss = 0.35 + 1.5 * fract(vSeed * 7.31); // some hairs catch the light more than others
        vec3 t1 = normalize(t + n * (0.06 + jitter)), t2 = normalize(t + n * (-0.10 + jitter));
        vec3 sky = mix(vec3(0.55, 0.51, 0.48), vec3(1.0, 1.02, 1.08), n.y * 0.5 + 0.5);
        vec3 color = sky * open * (base * 1.1 + vec3(0.0100, 0.0115, 0.0140) * gloss * (0.35 + 0.65 * n.y));
        for (int i = 0; i < LIGHTS; i++) {
          vec3 l = lightDir[i], h = normalize(l + v);
          float facing = dot(n, l);
          float shade = i == 0 ? lit : open * open;
          float c = dot(t, l);
          float body = sqrt(max(0.0, 1.0 - c * c)) * clamp((facing + 0.35) / 1.35, 0.0, 1.0);
          float front = smoothstep(-0.25, 0.35, facing);
          vec3 shine = vec3(0.86, 0.96, 1.12) * 0.135 * gloss * glint(t1, h, 80.0) + base * 2.6 * glint(t2, h, 14.0);
          color += lightColor[i] * shade * (base * body + shine * tone * front);
        }
        gl_FragColor = vec4(color, 1.0);
        #include <colorspace_fragment>
      }
    `,
  });

const shadowMaterial = (resolution) =>
  new ShaderMaterial({
    side: DoubleSide,
    uniforms: { resolution: { value: new Vector2(resolution, resolution) }, thickest: { value: 3.5 } },
    vertexShader: /* glsl */ `
      ${RIBBON}
      attribute vec4 look;
      varying vec2 vDepth;
      void main() {
        gl_Position = projectionMatrix * ribbon(look.x);
        vDepth = gl_Position.zw;
      }
    `,
    fragmentShader: /* glsl */ `
      #include <packing>
      varying vec2 vDepth;
      void main() {
        gl_FragColor = packDepthToRGBA(0.5 * vDepth.x / vDepth.y + 0.5);
      }
    `,
  });

/**
 * Grows the hairs of one model.
 * share: part of the hairs to grow (1 = all). shadow: size of the shadow picture in pixels.
 */
export const createStrands = (buffer, { share, lights, shadow }) => {
  const mesh = new Mesh(buildGeometry(readGuides(buffer), share), strandMaterial(lights));
  mesh.name = "Strands";
  const { geometry, material } = mesh;
  const faces = geometry.index.count;
  const part = (amount) => geometry.setDrawRange(0, Math.floor((faces * amount) / 6) * 6);
  mesh.castShadow = true;
  mesh.customDepthMaterial = shadowMaterial(shadow);
  mesh.onBeforeShadow = () => part(mesh.userData.drawn / PASSES); // fewer but wider hairs give the same shadow
  mesh.onBeforeRender = (renderer) => {
    part(mesh.userData.drawn);
    renderer.getDrawingBufferSize(material.uniforms.resolution.value);
  };
  mesh.userData.drawn = 1;
  return mesh;
};

export const disposeStrands = (mesh) => {
  mesh.geometry.dispose();
  mesh.material.dispose();
  mesh.customDepthMaterial.dispose();
};

/** Draws fewer, thicker hairs, for devices that cannot keep up. */
export const thinOut = (mesh, amount) => {
  mesh.userData.drawn = Math.max(0.35, mesh.userData.drawn * amount);
  mesh.material.uniforms.thickest.value = mesh.userData.drawn ** -0.6;
};
