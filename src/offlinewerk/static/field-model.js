/* OfflineWerk's fixed Blender export profile: one identity mesh, indexed triangles,
   PBR colours, packed float positions/normals, no images or external resources. */
const GLB_MAGIC = 0x46546c67;
const JSON_CHUNK = 0x4e4f534a;
const BIN_CHUNK = 0x004e4942;
const LIMIT = 2 * 1024 * 1024;

export function decodeFieldModel(THREE, bytes) {
  function requireValue(test) {
    if (!test) throw new Error('Unsupported packaged field model.');
  }
  requireValue(bytes.byteLength >= 28 && bytes.byteLength <= LIMIT);
  const header = new DataView(bytes);
  const uint = offset => header.getUint32(offset, true);
  requireValue(uint(0) === GLB_MAGIC && uint(4) === 2 && uint(8) === bytes.byteLength && uint(16) === JSON_CHUNK);
  const jsonLength = uint(12), binHeader = 20 + jsonLength;
  requireValue(binHeader + 8 <= bytes.byteLength && uint(binHeader + 4) === BIN_CHUNK);
  const binStart = binHeader + 8;
  const data = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, jsonLength)));
  requireValue(binStart + uint(binHeader) === bytes.byteLength && data.buffers.length === 1 && !data.buffers[0].uri &&
    data.nodes.length === 1 && data.nodes[0].mesh === 0 && !data.nodes[0].matrix && !data.nodes[0].translation &&
    !data.nodes[0].scale && !data.nodes[0].rotation && data.meshes.length === 1 && !data.extensionsRequired &&
    !data.images && !data.animations && !data.skins && data.meshes[0].primitives.length <= 64);
  function attribute(index, vector) {
    const acc = data.accessors[index], view = data.bufferViews[acc.bufferView];
    const Constructor = vector ? Float32Array : ({5123: Uint16Array, 5125: Uint32Array})[acc.componentType];
    const width = vector ? 3 : 1;
    requireValue(Constructor && (vector ? acc.type === 'VEC3' && acc.componentType === 5126 : acc.type === 'SCALAR') &&
      !acc.sparse && view.buffer === 0 && !view.byteStride && Number.isSafeInteger(acc.count) && acc.count > 0);
    const length = width * acc.count, offset = acc.byteOffset || 0, viewOffset = view.byteOffset || 0;
    requireValue(offset >= 0 && viewOffset >= 0 && offset + length * Constructor.BYTES_PER_ELEMENT <= view.byteLength &&
      viewOffset + view.byteLength <= data.buffers[0].byteLength && binStart + viewOffset + view.byteLength <= bytes.byteLength);
    return new THREE.BufferAttribute(new Constructor(bytes, binStart + viewOffset + offset, length), width);
  }
  let triangles = 0;
  const parts = data.meshes[0].primitives.map(p => {
    requireValue(p.mode === undefined || p.mode === 4);
    const position = attribute(p.attributes.POSITION, true), normal = attribute(p.attributes.NORMAL, true);
    const indices = attribute(p.indices, false);
    triangles += indices.count / 3;
    requireValue(position.array.every(Number.isFinite) && normal.array.every(Number.isFinite) &&
      normal.count === position.count && indices.count % 3 === 0 &&
      triangles <= 30000 && indices.array.every(i => i < position.count));
    return {position, normal, indices, name: data.materials[p.material].name, surface: data.materials[p.material].pbrMetallicRoughness};
  });
  const scene = new THREE.Scene(), group = new THREE.Group();
  scene.background = new THREE.Color(0x243b39);
  scene.add(group, new THREE.HemisphereLight(0xfff7e9, 0x8c9585, 1.8));
  const light = new THREE.DirectionalLight(0xfff7ed, 2.2);
  light.position.set(-2, 4, 3);
  scene.add(light);
  for (const part of parts) {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', part.position);
    geometry.setAttribute('normal', part.normal);
    geometry.setIndex(part.indices);
    const surface = part.surface;
    const colour = new THREE.Color().fromArray(surface.baseColorFactor || [1, 1, 1]);
    const material = new THREE.MeshStandardMaterial({color: colour, side: THREE.DoubleSide,
      metalness: surface.metallicFactor ?? 1, roughness: surface.roughnessFactor ?? 1});
    material.userData.sourceName = part.name;
    material.userData.originalColour = material.color.clone();
    group.add(new THREE.Mesh(geometry, material));
  }
  const bounds = new THREE.Box3().setFromObject(group);
  const target = bounds.getCenter(new THREE.Vector3()), size = bounds.getSize(new THREE.Vector3());
  return {scene, target, distance: size.length() * 1.55, highlight(names = []) {
      for (const mesh of group.children) {
        const mat = mesh.material;
        mat.color.copy(mat.userData.originalColour);
        if (names.length && !names.includes(mat.userData.sourceName)) mat.color.multiplyScalar(.24);
      }
    },
    dispose() {
      const count = group.children.length;
      for (const mesh of group.children) { mesh.geometry.dispose(); mesh.material.dispose(); }
      scene.clear();
      return {geometries: count, materials: count, textures: 0};
    }};
}

export async function loadFieldModel(THREE, id, signal) {
  if (!/^[a-z][a-z0-9-]{0,63}$/.test(id)) throw new Error('Unknown field illustration.');
  const response = await fetch('/field/' + id + '.glb', {signal, redirect: 'error', credentials: 'same-origin'});
  const length = Number(response.headers.get('Content-Length'));
  if (!response.ok || !Number.isInteger(length) || length < 28 || length > LIMIT) throw new Error('Field model unavailable.');
  const bytes = await response.arrayBuffer();
  if (bytes.byteLength !== length) throw new Error('Incomplete field model.');
  return decodeFieldModel(THREE, bytes);
}
