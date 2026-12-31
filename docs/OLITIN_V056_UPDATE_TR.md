# Olitin v0.5.6 Güncelleme Dokümantasyonu

Olitin **v0.5.6**, `space3d` motorunu tam kapsamlı bir 3D + 2D oyun ve arayüz motoruna dönüştürür: tam fare ve pencere kontrolü, Roblox Studio tarzı 2D GUI + layout/modifier sistemi + `BillboardGui`, `ParticleEmitter2D` ve `ParticleEmitter3D`, `render`/`unfocusOnHide` frustum culling, `Material.Metal` + `materialAffectsMass`, Unity tarzı animasyonlu sprite sheet dokuları (`Texture.animated`), sahne sisi (`Fog`), 3D çarpışma/raycast ve **[@baturai](https://github.com/baturai)** tarafından geliştirilen **Olitin Studio (Linux GTK 4 IDE)** bu sürümle birlikte gelir.

> **Not:** GitHub Markdown önizleyicisi henüz `olitin` dilini yerleşik olarak tanımadığı için kod blokları en yakın renklendirmeyi sağlayan `lua` etiketiyle biçimlendirilmiştir. VS Code (`olitin-vscode-0.5.6.vsix`), Acode (`olitin-acode-0.5.6.zip`) ve Olitin Studio içinde tam v0.5.6 renklendirmesi çalışır.

---

## 1. Fare Sistemi (`MouseBehavior`), Pencere Kontrolü ve `closeKeybind`

* **`scene.closeKeybind`:** Sabit `ESC` ile kapanma kaldırıldı. Varsayılan olarak `"Alt+F4"` gelir; koddan `"Ctrl+Q"`, `"F10"` veya tamamen devre dışı bırakmak için `null` atanabilir.
* **`MouseBehavior` (`Default`, `LockCenter`, `LockCurrent`):**
  * `LockCenter` imleci otomatik gizlemez — gizlemek isteyen geliştirici ayrıca `scene.mouse.visible = false` yazar.
  * Kilit modları arasında geçiş (`TAB`, `ESC` vb.) tamamen geliştiricinin kendi kod kontrolündedir.
* **Fare API'si (`scene.mouse`):** `.position` (`Vec2`), `.delta` (`Vec2`), `.wheel`, `.visible`, `.behavior`, `.cursor`, `.isOverUI`, `.isDown("left"/"right"/"middle")`, `.wasPressed(...)`, `.wasReleased(...)`, `.setPosition(Vec2)`, `.setCursor("arrow"/"hand"/"crosshair"/"ibeam")`, `.raycast(maxDist?)`.
* **Klavye ve Pencere:** `scene.wasKeyPressed(key)`, `scene.wasKeyReleased(key)`, `scene.fullscreen`, `scene.resizable`, canlı `scene.fps`, ayrıca olay geri çağrıları (`onMouseDown`, `onMouseUp`, `onMouseMove`, `onMouseWheel`, `onKeyDown`, `onKeyUp`).

---

## 2. Roblox Tarzı 2D GUI Sistemi ve `BillboardGui` (`scene.gui`)

* **Bileşenler:** `Frame`, `TextLabel`, `TextButton`, `ImageLabel`, `ImageButton`, `ProgressBar`, `TextBox` (odaklanma, yazma, `onSubmit`), `ScrollingFrame` (fare tekerleği ile kaydırma) ve 3D objelerin üzerinde süzülen **`BillboardGui`**.
* **Layout & Görsel Modifier'lar (`elem.add(...)`):**
  * `UIListLayout` (`direction = "vertical"|"horizontal"`, `padding`, `horizontalAlign`, `verticalAlign`)
  * `UIGridLayout` (`cellSize`, `cellPadding`, `columns`)
  * `UIPadding` (`top`, `bottom`, `left`, `right` veya `all`)
  * `UICorner` (`radius`), `UIStroke` (`color`, `thickness`, `transparency`), `UIShadow` (`color`, `offset`, `transparency`, `blur`)
  * `UIGradient` (`colorA`, `colorB`, `rotation`), `UIScale` (`scale`), `UIAspectRatioConstraint` (`ratio`)
* **`glide` Uyumu:** `glide.create(hpBar, ...)` ile GUI elemanlarının konumu, boyutu, rengi, saydamlığı ve `ProgressBar.value` değerleri yumuşakça animasyonlanabilir.
* **Tıklama Koruması:** UI üzerine tıklandığında `scene.mouse.isOverUI == true` olur; arkadaki 3D sahneye yanlışlıkla tıklama geçmez.

---

## 3. `ParticleEmitter2D` ve `ParticleEmitter3D`

* **`ParticleEmitter2D`:** Bir 3D `Object3D`'ye eklendiğinde Roblox Studio gibi kameraya dönük billboard partiküller; bir 2D `UIElement`'e eklendiğinde `Vec2` ekseninde UI partikülleri üretir.
* **`ParticleEmitter3D`:** 1 veya daha fazla 3D `Mesh` (`meshes = { Mesh.cube(1), Mesh.pyramid(1) }`) verilebilir; partiküller gerçek 3D materyal, ışık ve 3 eksenli dönüşle fırlar. Bir 2D UI elemanına eklendiğinde hareket ekseni `Vec2` olur, ancak her partikül yine **dönen 3D perspektif mesh** olarak çizilir!
* **Ortak Özellikler ve Performans Koruması:** `lockedToObject` (`LockedToPart` karşılığı), `rate`, `lifetime`, `speed`, `spread`, `direction`, `rotationSpeed`, `sizeStart`/`sizeEnd`, `colorStart`/`colorEnd`, `transparencyStart`/`transparencyEnd`, `gravityScale`, **`maxParticles`** (varsayılan 2D=200, 3D=60), **`cullDistance`**, bellek havuzlama (pooling), `.emit(adet)` ve `.clear()`.

---

## 4. `render` (`focus`), `unfocusOnHide` ve Kamera Görüş Alanı Sorguları

* **`render` (`focus` takma adıyla):** Tüm `Object3D`, UI elemanları ve `ParticleEmitter2D`/`3D` nesnelerinde bulunan `bool` (varsayılan `true`). `false` yapıldığında öğe render hattına girmez.
* **`unfocusOnHide` (`bool`, varsayılan `false`):** `true` olan 3D nesneler kamera görüş açısından çıktığında otomatik `render = false` olur, görüş alanına dönünce tekrar `render = true` olur.
* **Kamera Sorguları:** `scene.camera.getVisibleObjects(maxDistance?)` ve `scene.camera.isVisible(obj, maxDistance?)`.

---

## 5. `Material.Metal`, `materialAffectsMass` ve `Texture.animated`

* **`Material.Metal`:** Yüksek yansımalı (`reflectance = 0.75`), metal renginde parlayan yeni materyal.
* **`materialAffectsMass` (varsayılan `false`):** Nesnede veya sahnede `true` yapıldığında `effectiveMass = mass * yoğunluk` hesaplanır (`Metal = 3.5x`, `Glass = 1.6x`, `None/Smooth = 1.0x`, `Straight = 0.9x`, `Shiny = 0.7x`, `Neon = 0.6x`). `massless = true` her zaman `0` kilitler.
* **Unity Tarzı Animasyonlu Dokular (`Texture.animated`):** Tek görselden yatay (`"horizontal"`, varsayılan, ör. `64x16`), dikey (`"vertical"`, ör. `16x64`) veya 2D ızgara (`cols`/`rows`) animasyonlu dokular. `.play()`, `.pause()`, `.stop()`, `.frame`, `.fps` ile kontrol edilir; 3D objelerde, `ImageLabel`'da ve `ParticleEmitter2D`'de çalışır.

```lua
variable ates = Texture.animated("fire_64x16.png", {
    frameWidth = 16, frameHeight = 16, fps = 10, direction = "horizontal", loop = true
})
```

---

## 6. Sahne Sisi (`Fog`), Çarpışma, Genel 3D Raycast & Çok Satırlı `from ... import (...)`

* **Sis:** `scene.fogEnabled = true`, `scene.fogColor`, `scene.fogStart`, `scene.fogEnd` (OpenGL ve yazılımsal motorun ikisinde de çalışır).
* **Çarpışma & Raycast:** `obj.intersects(digerObj)`, `scene.getCollisions(obj)` ve `scene.raycast(origin, dir, maxDist)`.
* **Sözdizimi Bonus:** Çok satırlı parantezli `from space3d import (Vec2, Vec3, Mesh, ...)` desteği eklendi.

---

## 7. Olitin Studio (Linux GTK 4 IDE) — [@baturai](https://github.com/baturai)

**[@baturai](https://github.com/baturai)** tarafından C++17 + GTK 4 ile geliştirilen **Olitin Studio**, temizlenip v0.5.6 sözdizimi renklendirmesiyle `olitin-studio/` klasörü altında projeye dahil edildi. Çoklu sekme, dosya ağacı, minimap, Zen modu, yerleşik terminal ve tek tıkla Çalıştır/Durdur desteği sunar.
