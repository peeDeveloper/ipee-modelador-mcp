# Acabamento de modelos do iPee Modelador com o Blender (Cycles): sombra de contato, quinas arredondadas, desgaste e sujeira em um só conjunto de texturas
import json, os, struct, sys, tempfile, traceback
import bpy, numpy as np


avisar = lambda v: None  # andamento de 0 a 1


def abrir(b):
    if b[:4] != b'iPB1': raise ValueError('Pacote inválido')
    n = struct.unpack_from('<I', b, 4)[0]; c = json.loads(b[8:8 + n]); return c, lambda k: b[8 + n + c['partes'][k][0]:8 + n + sum(c['partes'][k])]


def fechar(cab, blocos):
    partes, l, t = {}, [], 0
    for k, b in blocos.items(): partes[k] = [t, len(b)]; l.append(b + b'\0' * (-len(b) & 3)); t += len(l[-1])
    j = json.dumps({**cab, 'partes': partes}).encode(); j += b' ' * (-len(j) & 3); return b'iPB1' + struct.pack('<I', len(j)) + j + b''.join(l)


def limpar():
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.use_denoising = False; s.cycles.use_adaptive_sampling = False; s.render.use_persistent_data = False
    if os.environ.get('IPEE_FIOS'): s.render.threads_mode = 'FIXED'; s.render.threads = int(os.environ['IPEE_FIOS'])
    return s


def juntar(nome, pecas, F, I, mats):  # várias peças em um só objeto, com um material por peça
    pos, nor, idx, uv, cor, qual, n = [], [], [], {'uv1': [], 'uv0': []}, [], [], 0
    for k, p in enumerate(pecas):
        a, t = F(p['pos']).reshape(-1, 3), I(p['idx']); v = len(a); assert len(t) and t.max() < v, 'Malha inválida'; pos.append(a); nor.append(F(p['nor']).reshape(-1, 3)); idx.append(t.astype(np.int32) + n); qual.append(np.full(len(t) // 3, k, np.int32)); n += v
        for u, c in (('uv1', 'uv1'), ('uv0', 'uv')): uv[u].append(F(p[c]).reshape(-1, 2) if p.get(c) else np.zeros((v, 2), np.float32))
        cor.append(F(p['cor']).reshape(-1, 3) if p.get('cor') else np.ones((v, 3), np.float32))
    pos, nor, idx, cor = np.concatenate(pos), np.concatenate(nor), np.concatenate(idx), np.concatenate(cor); m = bpy.data.meshes.new(nome); nt = len(idx) // 3; zup = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], -1)
    m.vertices.add(n); m.vertices.foreach_set('co', zup(pos).ravel()); m.loops.add(nt * 3); m.loops.foreach_set('vertex_index', idx); m.polygons.add(nt); m.polygons.foreach_set('loop_start', np.arange(0, nt * 3, 3, dtype=np.int32)); m.polygons.foreach_set('material_index', np.concatenate(qual))
    for u, a in uv.items(): a = np.concatenate(a)[idx]; a[:, 1] = 1 - a[:, 1]; m.uv_layers.new(name=u).data.foreach_set('uv', a.ravel())
    m.color_attributes.new('cor', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[cor, np.ones(n, np.float32)].ravel()); m.uv_layers.active = m.uv_layers['uv1']; m.uv_layers['uv1'].active_render = True
    for x in mats: m.materials.append(x)
    m.update(); m.normals_split_custom_set_from_vertices(zup(nor)); o = bpy.data.objects.new(nome, m); bpy.context.scene.collection.objects.link(o); return o


def material(i, d, imgs, alvo, raio):
    m = bpy.data.materials.new(f'm{i}'); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N = lambda k, **a: (lambda n: [setattr(n, x, y) for x, y in a.items()] and n or n)(t.nodes.new(k)); L = t.links.new; saida = N('ShaderNodeOutputMaterial'); em = {}
    img = N('ShaderNodeTexImage', image=alvo); t.nodes.active = img
    if d is None: b = N('ShaderNodeBsdfDiffuse'); L(b.outputs[0], saida.inputs[0]); return m, None
    uv = N('ShaderNodeUVMap', uv_map='uv0'); mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = [d['_esc']] * 3; L(uv.outputs[0], mp.inputs[0])
    def tex(k, cor=False):
        if not d.get(k): return None
        n = N('ShaderNodeTexImage', image=imgs(d[k], cor)); L(mp.outputs[0], n.inputs[0]); return n.outputs[0]
    # cor
    c = N('ShaderNodeRGB'); c.outputs[0].default_value = (*d['cor'], 1); cor = c.outputs[0]
    def mul(a, b): n = N('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY', clamp_result=False); n.inputs[0].default_value = 1; L(a, n.inputs[6]); L(b, n.inputs[7]); return n.outputs[2]
    if (x := tex('tCor', True)): cor = mul(cor, x)
    if d.get('_cor'): a = N('ShaderNodeVertexColor', layer_name='cor'); cor = mul(cor, a.outputs[0])
    e1 = N('ShaderNodeEmission'); L(cor, e1.inputs[0])
    # rugosidade e metal
    orm = tex('tOrm'); sep = N('ShaderNodeSeparateColor') if orm else None
    if orm: L(orm, sep.inputs[0])
    def fator(v, s): n = N('ShaderNodeMath', operation='MULTIPLY'); n.inputs[0].default_value = v; n.inputs[1].default_value = 1; s and L(s, n.inputs[1]); return n.outputs[0]
    com = N('ShaderNodeCombineColor'); L(fator(d['rug'], sep and sep.outputs[1]), com.inputs[0]); L(fator(d['met'], sep and sep.outputs[2]), com.inputs[1]); L(fator(1, sep and sep.outputs[0]), com.inputs[2]); e2 = N('ShaderNodeEmission'); L(com.outputs[0], e2.inputs[0])
    # relevo: normal do material sobre a quina arredondada
    b = N('ShaderNodeBsdfDiffuse'); b2 = N('ShaderNodeBevel', samples=4); b2.inputs[0].default_value = raio
    if (x := tex('tNor')): nm = N('ShaderNodeNormalMap', uv_map='uv0'); nm.inputs[0].default_value = d.get('normal', 1); L(x, nm.inputs[1]); L(nm.outputs[0], b2.inputs[1])
    L(b2.outputs[0], b.inputs['Normal'])
    def passo(k): L({'cor': e1, 'orm': e2, 'nor': b}[k].outputs[0], saida.inputs[0])
    return m, passo


def srgb(x): return np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-6) ** (1 / 2.4) - .055)


def ruido(n, sem=3, oit=((8, .5), (32, .3), (128, .2))):  # manchas suaves para quebrar a repetição
    r = np.random.default_rng(sem); o = np.zeros((n, n), np.float32); p = 0
    for k, a in oit:
        g = r.random((k + 1, k + 1), np.float32); x = np.linspace(0, k, n, endpoint=False, dtype=np.float32); i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f); l = g[i] * (1 - f)[:, None] + g[i + 1] * f[:, None]; o += a * (l[:, i] * (1 - f) + l[:, i + 1] * f)
    return o


def folga(baixa, alta):  # maior distância entre a malha leve e a detalhada
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get(); r = 0
    for a, b in ((baixa, alta), (alta, baixa)):
        t = BVHTree.FromObject(b, dg); v = a.data.vertices; r = max(r, *(t.find_nearest(v[i].co)[3] for i in range(0, len(v), max(1, len(v) // 6000))))
    return r


def margem(px, n):  # estende as bordas das ilhas para não aparecer emenda
    cheio = px[..., 3] > .5
    for _ in range(n):
        soma = np.zeros_like(px[..., :3]); q = np.zeros(cheio.shape, np.float32)
        for e, d in ((0, 1), (0, -1), (1, 1), (1, -1)): f = np.roll(cheio, d, e); soma += np.roll(px[..., :3], d, e) * f[..., None]; q += f
        novo = ~cheio & (q > 0); px[novo, :3] = soma[novo] / q[novo, None]; cheio |= novo
    return px[..., :3]


def acabamento(cab, ler, pasta):
    s = limpar(); lado = max(64, min(cab['lado'], int(os.environ.get('LADO_MAX', 4096)))); feito = 0; F = lambda k: np.frombuffer(ler(k), np.float32); I = lambda k: np.frombuffer(ler(k), np.uint32); cache = {}
    def imgs(k, cor):
        if k not in cache:
            b = ler(k); p = os.path.join(pasta, k + ('.png' if b[:1] == b'\x89' else '.jpg')); open(p, 'wb').write(b); im = bpy.data.images.load(p)
            if max(im.size) > 512: im.scale(512, 512)
            im.pack(); im.colorspace_settings.name = 'sRGB' if cor else 'Non-Color'; cache[k] = im
        return cache[k]
    P = cab['pecas']; ext = np.concatenate([F(p['pos']).reshape(-1, 3) for p in P]); tam = float(np.linalg.norm(ext.max(0) - ext.min(0))); raio = min(.012, max(.0008, tam * .0035)); del ext
    alvo = bpy.data.images.new('alvo', lado, lado, alpha=True, float_buffer=False); vazio = material(0, None, imgs, alvo, raio)[0]; passos = {}
    def mat(p):
        k = p['mat'], bool(p.get('cor')), round(p.get('esc', 1), 2)
        if k not in passos: passos[k] = material(len(passos) + 1, {**cab['mats'][k[0]], '_cor': k[1], '_esc': k[2]}, imgs, alvo, raio)
        return passos[k][0]
    G = {k: [p for p in P if f(p)] for k, f in (('leve', lambda p: p.get('alta')), ('igual', lambda p: p['usa'] == 'atlas' and not p.get('alta')), ('sombra', lambda p: p['usa'] == 'sombra'), ('resto', lambda p: not p['usa']))}
    O = {k: juntar(k, l, F, I, [mat(p) for p in l] if k in ('leve', 'igual') else [vazio] * len(l)) for k, l in G.items() if l}; leve = O.get('leve'); alta = juntar('alta', [{**p['alta'], 'uv1': None} for p in G['leve']], F, I, [mat(p) for p in G['leve']]) if leve else None
    s.world = bpy.data.worlds.new('m'); s.world.light_settings.distance = min(1.2, max(.03, tam * .16)); b = s.render.bake; b.margin = 0; b.use_clear = False
    if leve: b.cage_extrusion = min(tam * .03, folga(leve, alta) * 1.2 + tam * .0005); b.max_ray_distance = b.cage_extrusion * 2.2
    def passe(tipo, quais, amostras, fundo, srgb=False):
        nonlocal feito
        alvo.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'; alvo.pixels.foreach_set(np.tile(np.array([*fundo, 0], np.float32), lado * lado)); s.cycles.samples = amostras
        for o in filter(None, map(O.get, quais)):
            bpy.ops.object.select_all(action='DESELECT'); b.use_selected_to_active = o is leve; o.select_set(True); bpy.context.view_layer.objects.active = o
            if leve: leve.hide_render = o is not leve; alta.select_set(o is leve)
            bpy.ops.object.bake(type=tipo)
        feito += 1; avisar(feito / 5); r = np.empty(lado * lado * 4, np.float32); alvo.pixels.foreach_get(r); return margem(r.reshape(lado, lado, 4), max(4, lado // 170))
    def liga(k):
        for _, f in passos.values(): f(k)
        return 'leve', 'igual'
    ao = passe('AO', ('leve', 'igual', 'sombra'), min(64, cab['amostras']), (1, 1, 1))[..., 0]; r = {}; R = np.full((lado, lado), .6, np.float32); M = np.zeros((lado, lado), np.float32)
    if passos:
        orm = passe('EMIT', liga('orm'), 1, (.6, 0, 1)); R, M, fino = orm[..., 0], orm[..., 1], orm[..., 2]; v = passe('NORMAL', liga('nor'), 5, (.5, .5, 1)) * 2 - 1; cor = passe('EMIT', liga('cor'), 1, (0, 0, 0), True); cor = np.where(cor <= .04045, cor / 12.92, ((cor + .055) / 1.055) ** 2.4)
        Q = np.clip((.985 - v[..., 2]) / .2, 0, 1); z = np.clip((v[..., 2:] - .35) / .35, 0, 1); v = v * z + np.array([0, 0, 1], np.float32) * (1 - z); nor = v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-4) * .5 + .5; n = ruido(lado); g2 = ruido(lado, 7, ((48, .5), (160, .3), (400, .2)))
        gasto = np.clip((Q * np.clip(ao * 1.6 - .5, 0, 1) - (1 - g2) * .8 + .1) * 3, 0, 1) * np.where(M > .4, 1, .55) * cab['desgaste']; suja = np.clip((1 - ao) * 1.15, 0, 1) * (.55 + .9 * n) * cab['sujeira']; lum = cor @ np.array([.21, .72, .07], np.float32); claro = np.where(M[..., None] > .4, cor * .5 + .3, cor * 1.5 + .04 + .06 * lum[..., None])
        cor = cor * (1 + (n[..., None] - .5) * .16); cor += (claro - cor) * gasto[..., None]; cor *= 1 - np.clip(suja, 0, .8)[..., None] * np.array([.62, .68, .76], np.float32); R = np.clip(R + (n - .5) * .22 - gasto * .14 + suja * .22, .04, 1)
        e = int(np.ceil(srgb(np.clip(np.quantile(cor, .999), .02, 1)) * 255)); f = e / 255; f = f / 12.92 if f <= .04045 else ((f + .055) / 1.055) ** 2.4; r['base'] = f'#{e:02x}{e:02x}{e:02x}'.encode()  # textura escura guardada clara: não perde tom no JPEG
        r['cor'] = salvar(srgb(np.clip(cor / f, 0, 1)), pasta, 93); r['nor'] = salvar(nor, pasta, 91)
    if passos: ao = ao * fino
    r['orm'] = salvar(np.stack([ao, R, M], -1), pasta, 88); return r


def salvar(a, pasta, q):
    h, w = a.shape[:2]; im = bpy.data.images.new('s', w, h, alpha=False); im.colorspace_settings.name = 'Non-Color'; im.pixels.foreach_set(np.dstack([a, np.ones((h, w), np.float32)]).astype(np.float32).ravel()); p = os.path.join(pasta, 's.jpg'); im.filepath_raw = p; im.file_format = 'JPEG'; im.save(quality=q); bpy.data.images.remove(im); return open(p, 'rb').read()


def executar(b):
    cab, ler = abrir(b)
    with tempfile.TemporaryDirectory() as t: return fechar({'ok': True, 'blender': bpy.app.version_string}, acabamento(cab, ler, t))


if __name__ == '__main__':
    fala = lambda *a: print('@', *a, flush=True); avisar = lambda v: fala('PASSO', round(v, 2))
    def fazer(e, s):
        with open(e, 'rb') as f: r = executar(f.read())
        with open(s, 'wb') as f: f.write(r)
    if sys.argv[-1] != '--servir': fazer(*sys.argv[-2:])
    else:
        os.name == 'posix' and os.nice(10)  # o servidor HTTP responde primeiro
        for l in sys.stdin:
            try: fazer(*l.split()); fala('OK')
            except Exception as e: traceback.print_exc(); fala('ERRO', str(e).split('\n')[0] or type(e).__name__)
