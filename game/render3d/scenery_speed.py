"""Frame-time savings that do not change the picture.

* the shop (keeper, stands, wares), barricades and columns never move, so they
  are drawn with the world (NumPy) instead of face by face in Python;
* chests, bones and corpses skip the faces turned away from the camera.

It also closes the pinholes that whole-pixel rounding leaves between stones of
different length: a few large plain areas in the colour of the ground and the
walls are painted before everything else.
"""

from __future__ import annotations

import math

from game.render3d.geometry import Mesh

# Models with open or inside-out surfaces keep all their faces.
OPEN_MODELS = frozenset((
    "item_ring", "item_ring_ward", "item_floor_key", "item_ankh", "shopkeeper",
    "item_dart", "item_tipped_dart", "item_incendiary_dart", "item_curare_dart"))
# Everything else that ``_add_props`` asks for stands still in the shop.
MOVING_PROPS = frozenset((
    "chest", "chest_open", "chest_locked", "chest_gold_open", "chest_diamond",
    "chest_diamond_open", "mimic_chest", "mimic_chest_gold", "mimic_chest_diamond",
    "bone_pile",
    "green_backpack", "barricade"))
GROUND_KINDS = frozenset((
    "floor", "carpet", "dais", "water", "lava", "sludge", "broken", "grass", "ember"))
SHOP_MODELS = frozenset(("pedestal", "shopkeeper"))
_EMPTY = Mesh()
_EMPTY_COLOR = (120, 90, 60)        # what the renderer reports for an empty mesh


def install(renderer) -> None:
    np, near = renderer.np, renderer.NEAR
    regional, tile_size = renderer.RA, renderer.TILE
    world = renderer.Renderer3D
    state = {"props": False, "cull": True}

    # --- standing props join the static world ------------------------------
    old_build, old_sync = world._build_static, world._sync_dynamic_cache
    old_draw = world.draw
    old_model, old_lod = renderer.build_model, renderer._lod_mesh
    old_barricade = regional.barricade_mesh

    def build_model(sprite, *args, **kwargs):
        state["cull"] = sprite.partition("@")[0] not in OPEN_MODELS
        if state["props"] and sprite not in MOVING_PROPS and (
                sprite in SHOP_MODELS or sprite.startswith("item_")
                or sprite == "stone_column"):
            return _EMPTY
        return old_model(sprite, *args, **kwargs)

    def lod_mesh(kind, color):
        if state["props"] and kind == "pile" and tuple(color) == _EMPTY_COLOR:
            return _EMPTY
        return old_lod(kind, color)

    def barricade_mesh(zone_key, variant):
        return _EMPTY if state["props"] else old_barricade(zone_key, variant)

    def _build_static(self, level):
        faces = old_build(self, level)
        for tx, ty, kind, scale in getattr(level, "barricades", ()):
            if kind == "barricade":
                if (self._asset_flags.get("barricade")
                        or level.zone.key not in regional.ZONE_REGION):
                    continue
                mesh = old_barricade(level.zone.key, regional.variant_at(tx, ty))
            else:
                mesh = old_model("stone_column")
            self._append_mesh(faces, mesh.scaled(scale), (tx, ty),
                              (tx + 0.5, ty + 0.5, 0.0), "barricade", glow=0.04)
        self._scenery_shop = shop_goods(level, self._scenery_hero)
        for tile, goods in self._scenery_shop.items():
            faces.extend(shop_faces(self, tile, goods))
        return faces

    def shop_goods(level, player) -> dict:
        """What stands in the shop: tile -> ((sprite, colour, x, y, ...), ...)."""
        from game.data.items import item_visual
        shop, out = getattr(level, "shop", None), {}
        if not shop:
            return out

        def put(x, y, *look):
            tile = (int(x // tile_size), int(y // tile_size))
            row = (look[0], look[1], x / tile_size, y / tile_size, *look[2:])
            if row not in out.setdefault(tile, []):
                out[tile].append(row)

        kx, ky = shop["keeper"]
        facing = shop.get("keeper_facing")
        if facing is None:
            door = shop.get("door") or getattr(level, "shop_door", None)
            if door is None:
                facing = (0.0, 1.0)
            else:
                dx = (door[0] + 0.5) * tile_size - kx
                dy = (door[1] + 0.5) * tile_size - ky
                length = math.hypot(dx, dy) or 1.0
                facing = (dx / length, dy / length)
        put(kx, ky, "shopkeeper", None, 0.0, 1.0, 0.35,
            renderer.entity_yaw("shopkeeper", facing))
        for entry in shop.get("stock", ()):
            if entry.get("x") is None or entry.get("y") is None:
                continue
            put(entry["x"], entry["y"], "pedestal", None, 0.0, 1.0, 0.12, 0.0)
            sold = entry.get("sold")
            key = entry.get("display_key") if sold else entry["key"]
            if key:
                put(entry["x"], entry["y"], item_visual(key, player),
                    tuple(renderer.item_display_color(key, player)), 0.70, 0.85,
                    0.18 if sold else 0.22, 0.0)
        return out

    def shop_faces(self, tile, goods) -> list:
        built = []
        for sprite, color, x, y, z, scale, glow, yaw in goods:
            mesh = old_model(sprite, color) if color else old_model(sprite)
            if yaw:
                mesh = mesh.rotated_z(yaw)
            if scale != 1.0:
                mesh = mesh.scaled(scale)
            self._append_mesh(built, mesh, tile, (x, y, z), "shop", glow=glow,
                              two_sided=sprite.partition("@")[0] in OPEN_MODELS)
        return built

    def _sync_dynamic_cache(self, level):
        """A sale changes one stand: rebuild that tile, not the floor."""
        goods, before = shop_goods(level, self._scenery_hero), self._scenery_shop
        if goods != before:
            for tile in goods.keys() | before.keys():
                if goods.get(tile) == before.get(tile):
                    continue
                bucket = [face for face in self._static_faces_by_tile.get(tile, ())
                          if face.kind != "shop"]
                bucket += shop_faces(self, tile, goods.get(tile, ()))
                self._static_faces_by_tile[tile] = bucket
                self._static_grid[tile] = self._pack_static(bucket)
                self._static_grid_far[tile] = self._pack_static(
                    self._coarse_faces(bucket, tile))
                for cache in (self._np_tile_cache, self._np_tile_cache_far,
                              self._np_tile_cache_lod, self._np_tile_cache_muted):
                    cache.pop(tile, None)
            self._scenery_shop = goods
            self._np_view_key = self._np_view = None
            self._np_light_sig = self._np_lit = None
            self._np_proj = self._bg_cache = self._scene_cache = None
            self._static = None
            self._static_version += 1
            self._static_proj_key = None
        old_sync(self, level)

    def draw(self, surface, level, engine, player, *args, **kwargs):
        self._scenery_hero = player
        return old_draw(self, surface, level, engine, player, *args, **kwargs)

    world._scenery_hero = None
    world._sync_dynamic_cache = _sync_dynamic_cache
    world.draw = draw
    renderer.build_model = build_model
    renderer._lod_mesh = lod_mesh
    regional.barricade_mesh = barricade_mesh
    world._build_static = _build_static

    # --- moving and lying things --------------------------------------------
    def visible_projection(camera, always_cull):
        """``project_face`` that answers None for faces nobody can see."""
        camera._ensure()
        px, py, pz = camera._position
        lx, ly, lz = camera._look
        rx, ry, rz = camera._right
        ux, uy, uz = camera._up
        focal, cx, cy = camera._focal, camera.center_x, camera.center_y
        width, height = camera.view_w, camera.view_h

        def project(vertices):
            points, total = [], 0.0
            for x, y, z in vertices:
                x -= px
                y -= py
                z -= pz
                depth = x * lx + y * ly + z * lz
                if depth <= near:
                    return None
                points.append((int(cx + (x * rx + y * ry + z * rz) / depth * focal),
                               int(cy - (x * ux + y * uy + z * uz) / depth * focal)))
                total += depth
            if always_cull or (always_cull is None and state["cull"]):
                # Sign of the outline on the screen: faces turned away from the
                # camera run the other way round.
                (ax, ay), previous, area = points[0], points[1], 0
                for point in points[2:]:
                    area += ((previous[0] - ax) * (point[1] - ay)
                             - (previous[1] - ay) * (point[0] - ax))
                    previous = point
                if area < 0:
                    return None
            if (all(p[0] < 0 for p in points) or all(p[0] >= width for p in points)
                    or all(p[1] < 0 for p in points)
                    or all(p[1] >= height for p in points)):
                return None
            return points, total / len(points)

        return project

    def quicker(name, always_cull, props=False):
        original = getattr(world, name)

        def method(self, *args, **kwargs):
            camera = self.camera
            camera.project_face = visible_projection(camera, always_cull)
            state["props"] = props
            try:
                return original(self, *args, **kwargs)
            finally:
                state["props"] = False
                del camera.project_face
        method.__name__ = name
        setattr(world, name, method)

    quicker("_add_props", None, props=True)
    quicker("_add_corpses", True)
    quicker("_add_items", False)

    # --- static world -------------------------------------------------------
    if np is None:
        return

    # --- undercoat ----------------------------------------------------------
    old_prepare = world._np_prepare_view
    reach = 3                      # tiles per area; keeps the lighting local

    def plain_surfaces(self, tile):
        """Ground (height, colour) and wall sides of a tile, cached per level."""
        cache = self._scenery_plain
        bucket = self._static_faces_by_tile.get(tile, ())
        known = cache.get(tile)
        if known is not None and known[0] is bucket:
            return known[1]             # a changed tile always gets a new list
        ground, sides = {}, set()
        for face in bucket:
            nx, ny, nz = face.normal
            if face.kind == "wall":
                if nz < 0.5:
                    sides.add((round(nx), round(ny)))
                    self._scenery_tones.setdefault("wall", face.color)
            elif nz > 0.99 and face.kind in GROUND_KINDS and face.center[2] < 0.5:
                entry = ground.setdefault((face.kind, round(face.center[2], 2)), [0.0] * 4)
                area = world._face_area(face)
                for i, value in enumerate((1.0, *face.color)):
                    entry[i] += area * value
            elif face.kind in ("stairs", "stairs_down", "chasm"):
                ground.clear()
                break
        best = None
        full = [(key, e) for key, e in ground.items() if e[0] > 0.98]
        if full:
            # The cover on top wins over the floor it hides.
            (kind, z), e = max(full, key=lambda item: item[0][1] + (item[0][0] != "floor"))
            if kind == "carpet":        # the plain cloth itself, see ``_FIELD``
                best = (z, renderer._carpet_field(bucket) or tuple(int(c / e[0]) for c in e[1:]))
            else:
                tone = tuple(int(c / e[0]) for c in e[1:])
                best = (z, self._scenery_tones.setdefault((kind, z), tone))
        cache[tile] = bucket, (best, sides)
        return best, sides

    def undercoat(self, tiles):
        """Large quads: (points, normal, colour)."""
        ground, runs, out = {}, {}, []
        for tile in tiles:
            best, sides = plain_surfaces(self, tile)
            if best:
                ground[tile] = best
            for side in sides:
                runs.setdefault(side, set()).add(tile)
        for x, y in sorted(ground):
            best = ground.pop((x, y), None)
            if best is None:
                continue
            w = h = 1
            while w < reach and ground.get((x + w, y)) == best:
                w += 1
            while h < reach and all(ground.get((x + i, y + h)) == best for i in range(w)):
                h += 1
            for j in range(h):
                for i in range(w):
                    ground.pop((x + i, y + j), None)
            z, tone = best
            out.append((((x, y, z), (x + w, y, z), (x + w, y + h, z), (x, y + h, z)),
                        (0.0, 0.0, 1.0), tone))
        top, tone = renderer.WALL_TOP, self._scenery_tones.get("wall", (60, 60, 60))
        for (nx, ny), row in runs.items():
            for x, y in sorted(row):
                if (x, y) not in row:
                    continue
                n = 0
                while n < reach and (x + n * abs(ny), y + n * abs(nx)) in row:
                    row.discard((x + n * abs(ny), y + n * abs(nx)))
                    n += 1
                ax, ay = x + (nx > 0), y + (ny > 0)
                bx, by = ax + n * abs(ny), ay + n * abs(nx)
                out.append((((ax, ay, 0.0), (bx, by, 0.0), (bx, by, top), (ax, ay, top)),
                            (float(nx), float(ny), 0.0), tone))
        return out

    def blocks(self, tiles):
        """Undercoat in fixed blocks: a step only works out the changed ones."""
        parts, out, cache = {}, [], self._scenery_blocks
        for tile in tiles:
            parts.setdefault((tile[0] // reach, tile[1] // reach), []).append(tile)
        for part in parts.values():
            key = frozenset(part)
            surfaces = [plain_surfaces(self, tile) for tile in key]
            known = cache.get(key)
            if known is None or known[0] != surfaces:
                known = cache[key] = surfaces, undercoat(self, part)
            out += known[1]
        return out

    def _np_prepare_view(self, visible_tiles, key, focus=None, active_tiles=None,
                         render_tiles=None, far_beyond=None):
        if self._np_view_key == key and self._np_view is not None:
            return self._np_view
        if self._scenery_plain_for is not self._static_level:
            self._scenery_plain, self._scenery_tones, self._scenery_blocks = {}, {}, {}
            self._scenery_plain_for = self._static_level
        view = old_prepare(self, visible_tiles, key, focus, active_tiles,
                           render_tiles, far_beyond)
        base, count = len(view["V"]), len(view["I"])
        view["UNDER"] = count
        lit = frozenset(visible_tiles or ()) if active_tiles is None else active_tiles
        rest = frozenset(render_tiles or ()) - lit
        areas = blocks(self, lit) if count else []
        clear = len(areas)
        if count and rest:              # remembered rooms are drawn muted
            areas += blocks(self, rest)
        if not areas:
            return view
        n, width = len(areas), view["I"].shape[1]
        points = np.array([area[0] for area in areas], dtype=np.float64)
        index = np.empty((n, width), dtype=np.int32)
        index[:, :4] = base + np.arange(4 * n).reshape(n, 4)
        index[:, 4:] = index[:, 3:4]
        weight = np.zeros((n, width))
        weight[:, :4] = 1.0
        extra = {
            "V": points.reshape(-1, 3), "I": index, "M": weight,
            "L": np.full(n, 4, dtype=np.int32),
            "NRM": np.array([area[1] for area in areas]), "CEN": points.mean(axis=1),
            "TWO": np.zeros(n, dtype=bool), "GLOW": np.zeros(n),
            "COL": np.array([area[2] for area in areas], dtype=np.float64),
            "FLG": np.zeros(n, dtype=np.int32), "TID": np.full(n, -1, dtype=np.int32),
            "MUTE": np.arange(n) >= clear, "GROUND": np.zeros(n, dtype=bool),
        }
        for name, rows in extra.items():
            view[name] = np.concatenate((view[name], rows))
        view["I_cols4"] = [view["I"][:, i] for i in range(4)]
        return view

    old_prewarm = world.prewarm_level

    def prewarm_level(self, level, player=None):
        spent = old_prewarm(self, level, player)
        if self._scenery_plain_for is self._static_level:
            for tile in self._static_faces_by_tile:
                plain_surfaces(self, tile)
        return spent

    world.prewarm_level = prewarm_level
    world._scenery_plain_for = None
    world._np_prepare_view = _np_prepare_view
