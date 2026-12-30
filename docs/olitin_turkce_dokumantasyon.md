# Olitin Programlama Dili — Resmi Dokümantasyon (v0.5.0)

**Olitin**, Lua'nın yalınlığı ile C/Java'nın tip güvenliğini ve Python'ın kütüphane ekosistemini tek çatıda birleştiren, kendi özgün akış kontrolü (`selfReturn`, `@Tag` sistemi, `this.Parent*`), yerleşik renk/tablo/matematik kütüphaneleri ve gömülü Python çalışma zamanına sahip modern bir programlama dilidir.

* **Dosya Uzantıları:** `.oli` ve `.olitin`
* **Çalışma Ortamı:** Kendi gömülü taşınabilir Python motoru (hedef PC'de Python kurulu olması gerekmez)

---

## İçindekiler

1. [Kurulum, CLI ve REPL](#1-kurulum-cli-ve-repl)
2. [Yorum Satırları ve Komut Ayırıcılar](#2-yorum-satırları-ve-komut-ayırıcılar)
3. [Veri Tipleri ve Doğruluk (Truthiness)](#3-veri-tipleri-ve-doğruluk-truthiness)
4. [Değişkenler, Kısaltmalar ve Kapsam](#4-değişkenler-kısaltmalar-ve-kapsam)
5. [`@Tag` Sistemi](#5-tag-sistemi)
6. [Metinler (Strings) ve Şablonlar (`{ ... }`)](#6-metinler-strings-ve-şablonlar--)
7. [Sayı Ekleri, `#` Dönüştürücüsü ve Zincirleme](#7-sayı-ekleri--dönüştürücüsü-ve-zincirleme)
8. [Operatörler](#8-operatörler)
9. [Tablolar (1-Tabanlı)](#9-tablolar-1-tabanlı)
10. [Akış Kontrolü (`if`, `switch`, Döngüler, `do`, `with`, `try`)](#10-akış-kontrolü)
11. [`selfReturn`, `return` ve `this.Parent` Navigasyonu](#11-selfreturn-return-ve-thisparent-navigasyonu)
12. [Fonksiyonlar (`function` / `fn`)](#12-fonksiyonlar-function--fn)
13. [Nesne Yönelimli Programlama (`class`)](#13-nesne-yönelimli-programlama-class)
14. [Zamanlama, `delay` ve `task` Yönetimi](#14-zamanlama-delay-ve-task-yönetimi)
15. [Çoklu Dosya (`require`)](#15-çoklu-dosya-require)
16. [Standart Kütüphaneler (`io`, `math`, `table`, `string`, `color` & `Color3`)](#16-standart-kütüphaneler)

> **Not:** Python kütüphanelerini (`tkinter`, `pygame`, `json`, `datetime` vb.) Olitin sözdizimiyle kullanmak için ayrı hazırlanan **[`OLITIN_PYIMPORT_GUIDE.md`](OLITIN_PYIMPORT_GUIDE.md)** rehberine bakabilirsiniz.

---

## 1. Kurulum, CLI ve REPL

### Komut Satırı (CLI) Kullanımı

```bash
# Bir Olitin dosyasını çalıştır
olitin dosya.oli
olitin run dosya.olitin

# Çalıştırdıktan sonra tüm global değişkenlerin son değerlerini listele
olitin dosya.oli --show

# Etkileşimli konsolu (REPL) aç
olitin
olitin repl

# Olitin'in gömülü Python ortamına paket kur
olitin pip install pygame
olitin pip install prompt_toolkit

# Sürüm ve yardım bilgisi
olitin --version
olitin --help
```

### REPL Komutları

REPL varsayılan olarak İngilizce açılır ve dil tercihini kalıcı olarak hatırlar.

| Komut | Açıklama |
| :--- | :--- |
| `:help` | Yardım menüsünü gösterir |
| `:vars` | Tanımlı değişkenleri listeler |
| `:clear` | Ekranı temizler |
| `:reset` | Hafızayı sıfırlar |
| `:lang en` / `:lang tr` | REPL dilini değiştirir ve kaydeder |
| `:exit` | REPL'den çıkar |

---

## 2. Yorum Satırları ve Komut Ayırıcılar

Olitin'de iki tür yorum vardır:

* **Tek satır yorum (`|`):** Satır sonuna kadar her şeyi gizler.
* **Satır içi / blok yorum (`|> ... <`):** Kodun tam ortasına bile yazılabilir.

```olitin
variable x = 10 | Bu bir tek satır yorumudur
| Bu satırın tamamı yorumdur

|> satır içi yorum < variable y = 20 | bu kod çalışır
variable |> isimden önce yorum < z = 30
```

Komutları yeni satırla ayırabileceğin gibi, tek satırda birden fazla komut yazmak için **noktalı virgül (`;`)** kullanabilirsin:

```olitin
variable a = 1; variable b = 2; print(a + b)
```

---

## 3. Veri Tipleri ve Doğruluk (Truthiness)

Olitin'in yerleşik veri tipleri:

| Tip | Anahtar Kelimeler | Kısaltma | Örnek |
| :--- | :--- | :--- | :--- |
| Tam Sayı | `int`, `integer` | `i` | `42`, `-7`, `8.5i` |
| Ondalıklı | `float` | `f` | `3.14`, `8f`, `.5` |
| Metin | `string`, `str` | `s` | `"abc"`, `'abc'`, `` `x={x}` `` |
| Mantıksal | `bool`, `boolean` | `b` | `true`, `false` |
| Boş | `null` | — | `null` |
| Tablo | `table` | `t` | `{1, 2, ad = "Olitin"}` |
| Renk | `color` | — | `color.red`, `Color3.fromRGB(255, 0, 0)` |

**Doğruluk (Truthiness) Kuralı:** Lua ile aynıdır — yalnızca `false` ve `null` yanlıştır (`falsy`). `0`, `""` ve `{}` koşullarda `true` kabul edilir.

---

## 4. Değişkenler, Kısaltmalar ve Kapsam

### Tam Sözdizimi
```text
[local | global] [const] [tip] variable isim [= değer]
```

* **`local` / `global`:** Yazılmazsa varsayılan **`global`** olur (dosya kökünde saklanır ve `require` ile dışarı açılır). `local` ise yalnızca bulunduğu blok/dosya içinde yaşar.
* **`const`:** Değişkenin sonradan değiştirilmesini yasaklar.
* **`tip`:** Verilirse değişkenin tipi kilitlenir; verilmezse dinamik olarak her tipe dönüşebilir. `float` değişkeni düz tam sayı aldığında otomatik `float` olur (`float variable x = 8` → `8.0`).
* **Değer verilmezse:** Hata vermez, varsayılan olarak `null` atanır.

### Uzun ve Kısa Yazım Varyantları

```olitin
| Serbest (dinamik) değişkenler
variable x = "abc"
x = 5               | Tipi değişebilir
v y = true          | 'variable' kısaltması 'v'
variable bos        | Değer verilmezse null

| Tip kilitli değişkenler
int variable a = 10
i v a2 = 10
float variable f1 = 8     | Otomatik 8.0 olur
f v f2 = 8.5
string variable s1 = "hi"
s v s2 = 'selam'
bool variable b1 = false
b v b2 = true
table variable t1 = {}
t v t2 = {1, 2, 3}

| Sabitler (const)
const variable pi = 3.14
c v sabit = "değişmez"
const int variable maxCan = 100
c i v minCan = 0

| Görünürlük (local / global) + tüm kombinasyonlar
local const int variable gizli = 10
l c i v gizli2 = 10
global const string variable acik = "Olitin"
g c s v acik2 = "Olitin"
local variable gecici = true
l v gecici2 = true
```

### Çoklu Tanımlama ve Takas (Swap)

```olitin
variable a, b = 10, 20
a, b = b, a          | a = 20, b = 10
```

---

## 5. `@Tag` Sistemi

Tag'ler bir ifadenin veya bildirimin hemen üstüne yazılır ve birden fazla tag üst üste kullanılabilir:

| Tag | İşlevi |
| :--- | :--- |
| `@NoNullable` | Değişkene `null` atanmasını (veya değersiz tanımlanmasını) yasaklar; fonksiyonda `null` dönmesini yasaklar. |
| `@NoAssignCancel` | `variable x = print(...)` içindeki `return` olmadan print çalıştığında atamanın iptal edilmesini engeller (`x` = `null` oluşur). |
| `@NoPrintCancel` | `print(...)` içindeki `{...}` bloğunda `return` çalışsa bile `print`'in iptal edilmesini engeller. |
| `@NoSelfReturnEffect` | Bir üst bloktan gelen `selfReturn` değerinin bu satıra etki etmesini engeller. |

```olitin
@NoNullable
variable isim = "Ahmet"
| isim = null   -> HATA!

@NoPrintCancel
@NoAssignCancel
variable sonuc = print(`durum: {if true then return 15 else selfReturn "ok" end}`)
```

---

## 6. Metinler (Strings) ve Şablonlar (`{ ... }`)

* **Düz Metinler (`"..."` ve `'...'`):** İçindeki `{...}` veya `|` karakterlerini olduğu gibi metin olarak tutar.
* **Şablon Metinler (`` `...` ``):** İçinde `{ ... }` açıldığında o bölüm metinden kopar ve **tam bir Olitin kod bloğu** olarak çalışır.

### Şablonların Çalışma Sırası
`print` ekrana yazmadan önce `{ ... }` içindeki tüm kodların bitmesini bekler:

```olitin
| Önce "xyz", sonra "abc " yazdırılır:
print(`abc {print("xyz")}`)

| İçeride döngü, değişken ve if kullanılabilir:
print(`Sonuc: {
    variable toplam = 0
    for i = 1, 5 do
        toplam += i
    end
    selfReturn toplam
}`)
| Çıktı: Sonuc: 15
| Not: 'toplam' local olmadığı için dışarıda da yaşamaya devam eder!
```

### Metin Birleştirme (`+` ve `..`)
* **`..` (Lua tarzı):** İki tarafı da otomatik metne çevirir (`"Skor: " .. 42` → `"Skor: 42"`).
* **`+` (Katı):** Yalnızca iki taraf da `string` ise birleştirir (`"A" + "B"` → `"AB"`).

---

## 7. Sayı Ekleri, `#` Dönüştürücüsü ve Zincirleme

### Sayı Ekleri ve `#` Modları

| Ek / Mod | Açıklama | Örnekler |
| :--- | :--- | :--- |
| `i` / `#i` | Küsuratı kesip `int` yapar | `8.5i` → `8`, `x#i` |
| `f` / `#f` | `float` yapar | `8f` → `8.0`, `x#f` |
| `ir` / `#ir` | Yarım-yukarı tam sayıya yuvarlar | `8.5ir` → `9`, `8.4ir` → `8` |
| `ir<N>` / `#ir<N>` | En yakın `N` katına yuvarlar | `5ir10` → `10`, `4ir10` → `0`, `145#ir100` → `100` |
| `fr` / `#fr` | Tam sayı olsa bile her zaman `.5`'li yapar | `10fr` → `10.5`, `(100/3)#fr` → `33.5` |
| `fri` / `#fri` | En yakın `0.5` katına yuvarlar (`float` döner) | `33.1fri` → `33.0`, `33.33fri` → `33.5`, `33.9fri` → `34.0` |
| `#s` / `#b` | Metne veya bool'a çevirir | `42#s` → `"42"`, `1#b` → `true` |

### Fonksiyonlar ve Nokta Zincirleme (Dot-Chaining)

```olitin
| Fonksiyon hali:
toint("42")      | 42
tofloat("3.5")   | 3.5
tobool("true")   | true   ("false" -> false, sayı > 0 -> true, <= 0 -> false, table -> HATA)
tostring(123)    | "123"
type(123)        | "int"
len("Olitin")    | 6

| Zincirleme hali (parantezli veya parantezsiz):
(3 + 5).tostring | "8"
"42".toint       | 42
5.tofloat        | 5.0
1.tobool         | true
"merhaba".len    | 7
```

---

## 8. Operatörler

| Kategori | Operatörler |
| :--- | :--- |
| **Aritmetik** | `+`, `-`, `*`, `/`, `//` (küsuratsız bölme), `%` (mod), `**` (üs) |
| **Kök Alma** | `\/25\/` (karekök → `5.0`), `3\/27\/` (dereceli kök → `3.0`) |
| **Atama** | `=`, `+=`, `-=`, `*=`, `/=`, `//=`, `%=`, `**=`, `\/=` (`x \/= 3` → küpkök alıp atar) |
| **Karşılaştırma** | `==`, `!=`, `~=`, `<`, `<=`, `>`, `>=` |
| **Mantık** | `and`, `or`, `not` |
| **Üyelik** | `in`, `not in` (`if "a" in {"a", "b"} then`, `if "oli" in "olitin" then`) |

---

## 9. Tablolar (1-Tabanlı)

Olitin tabloları Lua gibi **1'den başlar** ve hem dizi hem sözlük (dictionary) olarak tek yapıda çalışır.

```olitin
table variable t = {"elma", "armut", ad = "Sepet", ["puan"] = 100}

| Okuma
print(t[1])       | "elma"
print(t.ad)       | "Sepet"
print(t["puan"])  | 100

| Yazma ve bileşik atama
t[1] = "kiraz"
t.ad = "Yeni Sepet"
t["puan"] += 50
t["yeni"] = true
```

---

## 10. Akış Kontrolü

### `if / else if / elseif / else / end`
Hem `else if` hem `elseif` desteklenir:

```olitin
if puan >= 90 then
    print("AA")
else if puan >= 70 then
    print("BB")
elseif puan >= 50 then
    print("CC")
else
    print("FF")
end
```

### `switch / case / default / end`
Otomatik kırılır (fallthrough olmaz); çoklu değer ve `:` veya `then` destekler:

```olitin
switch komut
    case "basla", "start":
        print("Oyun basladi")
    case "cikis" then
        print("Cikiliyor")
    default:
        print("Bilinmeyen komut")
end
```

### Döngüler (`while`, `repeat ... until`, `for`)

```olitin
| while
variable i = 3
while i > 0 do
    print(i)
    i -= 1
end

| repeat ... until (en az 1 kez çalışır; içindeki local 'until'de görünür)
repeat
    local variable cevap = input("Devam? (e/h): ")
until cevap == "h"

| Sayısal for (başlangıç, bitiş [, adım])
for i = 1, 10, 2 do
    if i == 5 then continue end
    if i == 9 then break end
    print(i)
end

| Tablo ve metin gezme
for k, v in pairs(t) do print(k, v) end
for idx, val in ipairs(liste) do print(idx, val) end
for x in {10, 20, 30} do print(x) end
for ch in "Olitin" do print(ch) end
```

### Tek Başına `do ... end`, `with` ve `try / catch`

```olitin
| Yerel kapsam açan do bloğu
do
    local variable gecici = 99
    print(gecici)
end

| with (otomatik temizlik / kapatma)
with color.cyan do
    print("Bu metin camgobegi renginde!")
end

with io.open("not.txt", "w") as f do
    f.write("Merhaba Olitin!\n")
end

| try / catch / finally + throw
try
    variable sayi = toint("abc")
catch hata
    print("Yakalandi:", hata)
finally
    print("Temizlik bitti")
end
```

---

## 11. `selfReturn`, `return` ve `this.Parent` Navigasyonu

### `selfReturn` vs `return`

* **`return`:** İç içe tüm `if` / şablon / fonksiyon akışını bitirir. `variable x = print(...)` içindeyken `return 15` yapılırsa `print` iptal olur ve `x` doğrudan `15` değerini alır.
* **`selfReturn`:** Yalnızca içinde bulunduğu **tek bloktan** çıkar ve taşıdığı değeri (tekli veya çoklu) **hemen bir sonraki satıra** (ömür: 1 satır) aktarır.

```olitin
if true then
    if true then
        selfReturn 15
    end
    print("Deger:")       | Çıktı: Deger: 15
end

if true then
    if true then
        selfReturn 10, 20
    end
    variable a, b         | a = 10, b = 20
end
```

### `this.Parent` Kapsam Navigasyonu

Blok içinde `local` ile gölgelenen (shadowing) bir dış değişkene ulaşmak için:

* `this.Parent.x` → 1 üst bloktaki `x`
* `this.Parent3.x` → 3 üst bloktaki `x`
* `this.Parent*.x` → En üstteki (dosya kökü) `x`

```olitin
variable x = 5
if x >= 5 then
    local variable x = 50
    this.Parent.x = x     | Dışarıdaki x artık 50!
end
```

---

## 12. Fonksiyonlar (`function` / `fn`)

Lua gibi serbest, C/Java gibi tipli veya ikisinin karışımı şeklinde yazılabilir:

```olitin
| Serbest (Lua tarzı)
function topla(a, b)
    return a + b
end

| Tipli + varsayılan değer + görünürlük + kısaltma (fn)
local int function carp(int a, int b = 2)
    return a * b
end

l i fn kare(i x)
    return x * x
end

| void dönüş ve çoklu dönüş
void function selamla(string ad = "Misafir")
    print("Merhaba", ad)
end

function bol(a, b)
    return a // b, a % b
end
variable bolum, kalan = bol(17, 5)

| Anonim fonksiyon ve isimli argümanlar
variable ikiKati = fn(x) return x * 2 end
print(carp(b = 10, a = 3))
```

---

## 13. Nesne Yönelimli Programlama (`class`)

Kalıtım (`extends`), `super`, `this`, `new`, `isinstance` ve özel metotlar (`init`, `tostring`, `__enter`, `__exit`) desteklenir:

```olitin
class Karakter
    string variable ad
    int variable can = 100

    function init(string ad)
        this.ad = ad
    end

    void function hasarAl(int miktar)
        this.can -= miktar
    end

    string function tostring()
        return `{this.ad} (Can: {this.can})`
    end
end

class Patron extends Karakter
    int variable zirh = 20

    function init(string ad, int zirh)
        super(ad)
        this.zirh = zirh
    end

    void function hasarAl(int miktar)
        local int variable net = math.max(0, miktar - this.zirh)
        super.hasarAl(net)
    end
end

variable p = Patron("Ejderha", 15)  | veya: new Patron("Ejderha", 15)
p.hasarAl(40)
print(p, isinstance(p, Karakter))
```

---

## 14. Zamanlama, `delay` ve `task` Yönetimi

* **`wait(saniye)`:** Mevcut görevi belirtilen süre bekletir (`task.wake` ile erken uyandırılabilir).
* **`delay`:** Ana akışı durdurmadan arka planda çalışır ve bir `TaskHandle` döndürür.

```olitin
| Kısa kullanım
variable t1 = delay(2, print("2 saniye sonra!"))

| Blok kullanımı
variable t2 = delay(1.5) do
    print("1.5 saniye gecti")
end

| İptal etme
task.cancel(t1)   | veya t1.cancel()

| Başka bir dosyayı arka planda çalıştırıp içindeki wait()'i iptal etme
variable isci = task.runFile("arka_plan.oli")
wait(0.2)
task.cancel(isci) | veya sadece wait()'i geçmek için: task.wake(isci)
```

Diğer `task` fonksiyonları: `task.spawn(fn)`, `task.join(handle)`, `task.register(isim)`, `task.get(isim)`, `task.cancelAll()`.

---

## 15. Çoklu Dosya (`require`)

```olitin
| araclar.oli
local variable gizli = 123
variable surum = "1.0"
function topla(a, b) return a + b end
```

```olitin
| main.oli
variable araclar = require("araclar")
print(araclar.surum, araclar.topla(3, 4))
| araclar.gizli -> null (local olduğu için dışarı sızmaz)
```

Dosya kendi içinde `return <değer>` döndürürse `require` doğrudan o değeri verir; döndürmezse tüm `global` tanımları bir tablo halinde sunar.

---

## 16. Standart Kütüphaneler

* **`io`:** `print(...)`, `input([mesaj])`, `io.read(["*l" | "*n"])`, `io.write(...)`, `io.open(yol, mod)`
* **`math` (Luau tam set):** `pi`, `huge`, `e`, `tau`, `abs`, `acos`, `asin`, `atan`, `atan2`, `ceil`, `clamp`, `cos`, `cosh`, `deg`, `exp`, `floor`, `fmod`, `frexp`, `ldexp`, `lerp`, `log`, `log10`, `map`, `max`, `min`, `modf`, `noise` (3B Perlin), `pow`, `rad`, `random`, `randomseed`, `round`, `sign`, `sin`, `sinh`, `sqrt`, `tan`, `tanh`
* **`table` (Luau tam set):** `insert`, `remove`, `find`, `contains`, `concat`, `sort`, `clone`, `clear`, `freeze`, `isfrozen`, `create`, `move`, `pack`, `unpack`, `maxn`, `keys`, `values`
* **`string` (Luau, 1-tabanlı + zincirleme):** `upper`, `lower`, `len`, `reverse`, `trim`, `rep`, `sub`, `split`, `byte`, `char`, `find`, `match`, `gmatch`, `gsub`, `format`, `startswith`, `endswith`, `replace`
* **`color` & `Color3`:**
  * 28 hazır renk: `color.black`, `color.white`, `color.red`, `color.green`, `color.blue`, `color.cyan`, `color.yellow`, `color.gold`, `color.purple`, `color.orange` vb.
  * Oluşturma: `Color3.new(r, g, b)`, `Color3.fromRGB(255, 128, 0)`, `Color3.fromHSV(h, s, v)`, `Color3.fromHSL(h, s, l)`, `Color3.fromHex("#FF8000")`
  * Metotlar: `c.Lerp(hedef, t)`, `c.ToHSV()`, `c.ToHSL()`, `c.ToRGB()`, `c.hex`, `c.paint("metin")`, `color.set(c)`, `color.bg(c)`, `color.reset()`