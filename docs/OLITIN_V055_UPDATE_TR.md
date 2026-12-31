# Olitin v0.5.5 Güncelleme Dokümantasyonu

Olitin **v0.5.5**, VS Code editöründe gerçek zamanlı **kırmızı dalgalı sözdizimi hata denetleyicisi** (`olitin check`) ve Olitin'in yerleşik 3D grafik, fizik, iskelet animasyonu ve konumsal ses motoru olan **`space3d`** kütüphanesini getirir.

> **Not:** GitHub Markdown önizleyicisi henüz `olitin` dilini yerleşik olarak tanımadığı için kod blokları en yakın renklendirmeyi sağlayan `lua` etiketiyle biçimlendirilmiştir. VS Code'da `olitin-vscode-0.5.5.vsix` eklentisi kurulu olduğunda `.oli` / `.olitin` dosyalarında tam renklendirme ve canlı kırmızı/sarı uyarılar çalışır.

---

## 1. VS Code Canlı Kırmızı Hata Denetimi (`olitin check`)

Olitin artık kodu çalıştırmadan önce gerçek `Lexer` ve `Parser` üzerinden sözdizimi kontrolü yapar:

* **Komut Satırı:** `olitin check dosya.oli` veya `olitin check --stdin --json`
* **VS Code Eklentisi (`v0.5.5`):** Sen yazarken (~240 ms sonra) hatalı sözdizimini (ör. `variable = 1`, kapanmamış `end`, eksik parantez veya bilinmeyen `@Tag`) **kırmızı dalgalı çizgiyle** anında işaretler ve üzerine gelindiğinde kesin sebebi gösterir (`expected a variable name, found '='`).
* Mevcut `@Deprecated`/`@Dep` üstü çizili gösterimi ve gereksiz `@SCES` / sınıf dışı `@Override` sarı uyarılarıyla birlikte çalışır.

---

## 2. `space3d` Yerleşik 3D Motoru

Tek bir sade API ile 5 farklı arka ucu destekler (`backend = "auto"`):

| Motor | Nasıl Seçilir? | Özellikler |
| :--- | :--- | :--- |
| **`opengl`** | `olitin pip install pygame moderngl pillow` kuruluysa otomatik | Donanım hızlandırmalı OpenGL 3.3, Z-buffer, shader'lar, dokular, Skybox ve dinamik `Shiny` ışıkları |
| **`pygame`** | Yalnızca `pygame` kuruluysa otomatik | Ekstra GPU sürücüsü gerektirmeyen akıcı yazılımsal 3D pencere |
| **`tkinter`** | Ek paket yoksa Windows'ta yerleşik | Sıfır kurulumla çalışan pencereli 3D |
| **`terminal`** | Penceresiz ortamda otomatik | 24-bit ANSI yarım blok (`▀`) terminal 3D önizleme |
| **`headless`** | `Scene(..., "headless")` | Sunucusuz/test modu + `scene.saveFrame("kare.png")` ile PNG kare dışa aktarma |

### 2.1. `Vec3`, `Vec2` ve Yön Vektörleri (`lookVector`, `rightVector`, `upVector`)

* `Vec3(x, y, z)` ve `Vec2(x, y)` tüm aritmetik operatörleri (`+`, `-`, `*`, `/`, tekli `-v`), özel tür kilidini (`Vec3 variable pos`) ve **`glide` animasyonlarını** destekler.
* Her `Object3D` ve `Camera` üzerinde Roblox Studio tarzı **`.lookVector`**, **`.rightVector`** ve **`.upVector`** bulunur. Başına `-` koyduğunda ters yön elde edilir (`-obj.rightVector` = sol yön, `-obj.upVector` = aşağı yön).

```lua
import space3d
from space3d import Vec3, Mesh

variable sc = space3d.Scene(800, 600, "Yonler")
variable oyuncu = sc.add(Mesh.cube(1.0), { position = Vec3(0, 0, 5) })

variable ileri = oyuncu.lookVector
variable sol = -oyuncu.rightVector
variable asagi = -oyuncu.upVector
```

### 2.2. Hazır Şekiller, 6 Model Formatı ve İskelet / Kemik Animasyonu

* **Hazır Şekiller:** `Mesh.cube(size)`, `Mesh.box(w, h, d)`, `Mesh.pyramid(size, h)`, `Mesh.sphere(r, seg, rings)`, `Mesh.plane(w, d)`, `Mesh.cylinder(r, h, seg)`
* **Yüklenebilen Model Formatları:** `Mesh.load("dosya")` uzantıyı otomatik algılar:
  * **`.obj`** (+ `.mtl` renk ve doku otomatik yükleme)
  * **`.fbx`** (ASCII & Binary, kemikler + skinning + animasyon eğrileri)
  * **`.gltf` / `.glb`** (Blender'ın önerilen modern formatı — dokular, kemikler ve tüm animasyon klipleri)
  * **`.stl`** (ASCII & Binary) ve **`.ply`**
* **Kemik ve Animasyon Kontrolü:** `obj.playAnimation("Walk", { loop = true, speed = 1.0 })`, `obj.pauseAnimation()`, `obj.stopAnimation()`, `obj.getBone("Arm")`, `obj.setBoneRotation("Arm", Vec3(0, 45, 0))`.

### 2.3. Dokular (`.png`, `.jpg`, `.bmp`, `.webp`, `.gif`) ve `Skybox`

* Blender modelinde gömülü doku varsa otomatik yüklenir; kendi oluşturduğun küplere de doğrudan `.png` / `.jpg` dosya yolu veya `Texture.load(...)` / `Texture.checker(...)` / `Texture.solid(...)` atanabilir.
* **`Skybox`:** Z-sırası her şeyin arkasında olan görsel arkaplan. Tek `.png`/`.jpg` görsel, 6 yüzlü küp harita (`{ front, back, left, right, up, down }`) veya iki renkli gökyüzü geçişi (`{ top = color.navy, bottom = color.cyan }`) destekler.

```lua
import space3d
from space3d import Mesh, Texture, Vec3

variable sc = space3d.Scene(800, 600, "Doku ve Skybox")
sc.setSkybox("gokyuzu.png")   | veya { top = color.navy, bottom = color.cyan }

variable kup = sc.add(Mesh.cube(2.0), {
    position = Vec3(0, 0, 5),
    texture = "tugla.png",    | .png, .jpg, .bmp vb.
    textureScale = space3d.Vec2(2, 2)
})
```

### 2.4. 6 Roblox Tarzı Materyal (`Material`)

| Materyal | Görünüm ve Işık Davranışı |
| :--- | :--- |
| **`Material.None`** | Standart düz yüzeyli 3D nesne |
| **`Material.Smooth`** | Yumuşatılmış tepe normalleri ve yumuşak geçişli gölgelendirme |
| **`Material.Neon`** | Karanlıkta kendi rengiyle parlar, çevresine ışık saçmaz |
| **`Material.Shiny`** | Kendi rengiyle parlar **ve** çevresindeki nesnelere kendi renginde nokta ışık yayar (`lightRange`, `lightIntensity`) |
| **`Material.Straight`** | Sıfır yansıma — `reflectance` her zaman `0` kilitlidir, ışık yansıtmaz |
| **`Material.Glass`** | Yarı saydam cam görünümü + Fresnel kenar parlaması |

Tüm nesnelerde ayrıca `color`, `reflectance` (`0.0–1.0`) ve `transparency` (`0.0–1.0`) ayarlanabilir.

### 2.5. Fizik, Yerçekimi, `Weld` ve Çift Taraflı `Link`

* **Sahne Yerçekimi:** `scene.gravityEnabled = true/false`, `scene.gravity = Vec3(0, -9.81, 0)`, isteğe bağlı taban düzlemi `scene.floorY = -2.5`.
* **Nesne Fiziği:** `anchored` (`true`/`false`), `mass`, `massless` (`true` ise kütlesi fizik hesaplarına `0` olarak katılır), **`gravityScale`** (`2.0` ile 2 kat yerçekimi, `0.0` ile yerçekimsiz), `velocity`, `applyForce(Vec3)`, `applyImpulse(Vec3)`.
* **`Weld` (Roblox `Part0 → Part1`):** `scene.weld(anaParca, bagliParca)` — `Part0` hareket ettikçe `Part1` sabit ofsetle takip eder.
* **`Link` (Eşit İki Ana Parça):** `scene.link(parcaA, parcaB)` — İkisi de eşit ana parçadır; `parcaA`'yı oynatırsan `parcaB`, `parcaB`'yi oynatırsan `parcaA` birlikte hareket eder ve fizikte tek rijit kütle paylaşırlar.

```lua
variable a = sc.add(Mesh.cube(), { position = Vec3(0, 5, 6), anchored = false, gravityScale = 2.0 })
variable b = sc.add(Mesh.cube(), { position = Vec3(2, 5, 6), anchored = false, massless = true })
variable bag = sc.link(a, b)   | Ikisi de ana parca!
```

### 2.6. Global, 3D (`Vec3`) ve 2D (`Vec2`) Konumsal Ses (`Sound`)

* **Global ses (konum yok):** `scene.playSound("muzik.wav", { volume = 0.7, loop = true })`
* **3D dünya konumu (`Vec3`):** Kameraya olan mesafeye göre sesi kısılır ve kameranın sağına/soluna göre stereo dengelenir (`scene.playSound("patlama.wav", Vec3(-6, 0, 4))` veya `{ attachTo = kup }`).
* **2D ekran konumu (`Vec2`):** Örneğin `Vec2(1, 0)` yalnızca sağ kulaktan, `Vec2(-1, 0)` yalnızca sol kulaktan ses verir.

### 2.7. `glide` + `space3d` Entegrasyonu

`glide.create(...)` artık doğrudan `Object3D`, `Camera` ve `Bone` nesnelerinin `position`, `rotation`, `scale`, `color`, `transparency` ve `reflectance` özelliklerini `OutIn` dahil tüm easing eğrileriyle yumuşakça animasyonlayabilir!
