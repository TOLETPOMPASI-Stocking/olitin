#include <gtk/gtk.h>
#include <glib/gstdio.h>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#elif defined(__APPLE__)
#include <mach-o/dyld.h>
#endif

#include <algorithm>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <vector>

struct MinimapSeg {
  int start_col = 0;
  int len = 0;
  uint8_t kind = 0;  // 0=plain 1=kw 2=builtin 3=func 4=type 5=str 6=comment 7=num 8=op
};

struct ThemeColors {
  std::string name = "Olitin Obsidian";
  std::string editor_bg = "#0f141f";
  std::string editor_fg = "#e2e8f0";
  std::string current_line = "#161f30";
  std::string accent = "#22d3ee";
  std::string keyword = "#c792ea";
  std::string builtin = "#22d3ee";
  std::string func = "#60a5fa";
  std::string type = "#fbbf24";
  std::string str = "#4ade80";
  std::string comment = "#64748b";
  std::string number = "#fb923c";
  std::string op = "#f472b6";
  std::string bracket = "#94a3b8";
  std::string tag = "#facc15";
};

enum PendingChord {
  CHORD_NONE = 0,
  CHORD_O = 1,  // Ctrl+O pressed -> waits for K (Open Folder), else Open File
  CHORD_K = 2,  // Ctrl+K pressed -> waits for O (Close Folder), else Close File
};

struct AcItem {
  std::string label;
  std::string kind;  // KW, LIB, TAG, MEM, VAR
};

struct DiagnosticItem {
  int line = 1;        // 1-based
  int start_col = 1;   // 1-based
  int end_col = 2;     // 1-based exclusive
  std::string message;
  bool is_warning = false;
  bool is_deprecated = false;
};

struct EditorTab {
  char* file_path = nullptr;
  char* display_name = nullptr;
  GtkTextBuffer* buffer = nullptr;
  std::string saved_content;
  bool dirty = false;
  std::vector<std::vector<MinimapSeg>> minimap_lines;
  std::vector<bool> block_lines;
  std::vector<DiagnosticItem> static_diags;
  std::vector<DiagnosticItem> syntax_diags;
  std::vector<DiagnosticItem> diagnostics;
  uint64_t diag_generation = 0;

  GtkWidget* tab_box = nullptr;
  GtkWidget* tab_button = nullptr;
  GtkWidget* title_label = nullptr;
  GtkWidget* dirty_dot = nullptr;
  GtkWidget* close_button = nullptr;
};

struct IdeState {
  GtkWidget* window = nullptr;
  GtkWidget* main_paned = nullptr;
  GtkWidget* center_paned = nullptr;
  GtkWidget* sidebar = nullptr;
  GtkWidget* console_panel = nullptr;
  GtkWidget* find_bar = nullptr;
  GtkWidget* tab_strip = nullptr;
  GtkWidget* file_list = nullptr;
  GtkWidget* folder_label = nullptr;
  GtkWidget* file_count_label = nullptr;
  GtkWidget* file_filter_entry = nullptr;
  GtkWidget* new_file_entry = nullptr;
  GtkWidget* new_file_popover = nullptr;
  GtkWidget* show_all_button = nullptr;

  GtkWidget* rail_files_btn = nullptr;
  GtkWidget* rail_search_btn = nullptr;
  GtkWidget* rail_console_btn = nullptr;
  GtkWidget* rail_minimap_btn = nullptr;
  GtkWidget* rail_wrap_btn = nullptr;
  GtkWidget* rail_zen_btn = nullptr;

  GtkWidget* crumb_project = nullptr;
  GtkWidget* crumb_file = nullptr;
  GtkWidget* crumb_wrap_btn = nullptr;
  GtkWidget* crumb_map_btn = nullptr;
  GtkWidget* crumb_zoom_label = nullptr;

  GtkWidget* text_view = nullptr;
  GtkWidget* line_gutter = nullptr;
  GtkWidget* minimap = nullptr;
  GtkWidget* minimap_frame = nullptr;
  GtkWidget* output_view = nullptr;
  GtkWidget* find_entry = nullptr;
  GtkWidget* find_count_label = nullptr;
  GtkWidget* run_button = nullptr;
  GtkWidget* stop_button = nullptr;
  GtkWidget* header_file_badge = nullptr;
  GtkWidget* header_dirty_dot = nullptr;
  GtkWidget* exec_meta_badge = nullptr;
  GtkWidget* console_dot = nullptr;
  GtkWidget* status_dot = nullptr;
  GtkWidget* status_label = nullptr;
  GtkWidget* cursor_label = nullptr;
  GtkWidget* lines_label = nullptr;
  GtkWidget* zoom_label = nullptr;
  GtkCssProvider* font_css = nullptr;

  char* project_folder = nullptr;
  std::vector<EditorTab*> tabs;
  EditorTab* active_tab = nullptr;

  GSubprocess* running_process = nullptr;
  int pending_streams = 0;
  bool process_exited = false;
  bool exit_signaled = false;
  int exit_code = -1;
  gint64 run_start_us = 0;
  bool stop_requested = false;
  bool is_cloning = false;

  bool sidebar_visible = true;
  bool console_visible = true;
  bool minimap_visible = true;
  bool word_wrap = false;
  bool zen_mode = false;
  bool prev_sidebar_before_zen = true;
  bool prev_console_before_zen = true;
  bool show_all_files = false;
  bool switching_tab = false;
  bool refreshing_files = false;
  bool shutting_down = false;

  // Find & Replace extra widgets
  GtkWidget* replace_row = nullptr;
  GtkWidget* replace_entry = nullptr;
  bool replace_visible = false;

  // Theme & Palette CSS provider
  ThemeColors theme;
  GtkCssProvider* theme_css = nullptr;
  GtkCssProvider* swatch_css = nullptr;
  GtkWidget* palette_window = nullptr;

  // Explorer tree state & context menu
  std::set<std::string> expanded_dirs;
  std::string selected_explorer_path;
  bool selected_explorer_is_dir = false;
  GtkWidget* explorer_ctx_popover = nullptr;
  GtkWidget* new_folder_btn = nullptr;

  // Autocomplete popup
  GtkWidget* ac_popover = nullptr;
  GtkWidget* ac_list = nullptr;
  std::vector<AcItem> ac_items;
  int ac_selected = 0;
  bool ac_visible = false;
  bool ac_inserting = false;
  gint ac_replace_start = 0;
  gint ac_replace_end = 0;

  // Chord shortcut state (Ctrl+O -> K, Ctrl+K -> O)
  PendingChord pending_chord = CHORD_NONE;
  guint chord_timer_id = 0;

  // Modal dialog guard (prevents auto-focus redirect while a modal dialog is open)
  bool modal_open = false;

#ifdef _WIN32
  HANDLE win_proc_handle = nullptr;
  bool win_proc_running = false;
#endif

  // Settings & Language ("tr" | "en")
  std::string language = "tr";
  bool live_diagnostics = true;
  bool restore_session = true;
  GtkWidget* settings_window = nullptr;

  // Translatable UI widgets (updated live when switching TR <-> EN)
  GtkWidget* hdr_new_btn = nullptr;
  GtkWidget* hdr_open_btn = nullptr;
  GtkWidget* hdr_save_btn = nullptr;
  GtkWidget* hdr_folder_btn = nullptr;
  GtkWidget* hdr_theme_btn = nullptr;
  GtkWidget* rail_palette_btn = nullptr;
  GtkWidget* rail_settings_btn = nullptr;
  GtkWidget* rail_snippets_btn = nullptr;
  GtkWidget* snippet_title_lbl = nullptr;
  GtkWidget* console_tab_btn = nullptr;
  GtkWidget* problems_tab_btn = nullptr;
  GtkWidget* problems_badge = nullptr;
  GtkWidget* console_stack = nullptr;
  GtkWidget* problems_list = nullptr;
  GtkWidget* diag_status_btn = nullptr;
  GtkWidget* diag_status_label = nullptr;
  GtkWidget* indent_badge = nullptr;
  GtkWidget* rep_one_btn = nullptr;
  GtkWidget* rep_all_btn = nullptr;
  GtkWidget* copy_out_btn = nullptr;
  GtkWidget* clear_out_btn = nullptr;
  GtkWidget* hide_console_btn = nullptr;
  GtkWidget* refresh_btn = nullptr;
  GtkWidget* open_folder_mini = nullptr;
  GtkWidget* add_file_menu = nullptr;
  GtkWidget* nf_title_lbl = nullptr;
  GtkWidget* nf_ok_btn = nullptr;
  bool showing_problems = false;

  // Persisted window geometry & splitter layout
  int win_width = 1240;
  int win_height = 760;
  bool win_maximized = false;
  int sidebar_paned_pos = 245;
  int console_paned_pos = 490;
  int saved_cursor_line = 1;
  int saved_cursor_col = 1;

  // Debounced live diagnostics timer
  guint diag_timer_id = 0;

  double minimap_drag_start_y = 0.0;
  int font_pt = 11;
  int untitled_counter = 1;
  guint highlight_timer_id = 0;
};

struct CloneContext {
  IdeState* state = nullptr;
  char* file_path = nullptr;
  char* working_directory = nullptr;
  char* repository_path = nullptr;
};

struct StreamContext {
  IdeState* state = nullptr;
  bool is_stderr = false;
};

struct SaveDialogContext {
  IdeState* state = nullptr;
  EditorTab* tab = nullptr;
  bool run_after = false;
  bool close_after = false;
};

struct SnippetCtx {
  IdeState* state = nullptr;
  GtkWidget* popover = nullptr;
  const char* code = nullptr;
};

static const char* const kSyntaxTags[] = {
    "keyword", "builtin", "func", "type", "string",
    "comment", "number",  "op",   "bracket", "tag", nullptr};

static const char* const kOlitinKeywords[] = {
    "class",    "extends", "super",      "this",      "new",      "struct",
    "enum",     "defer",   "function",   "fn",        "end",      "if",
    "elseif",   "else",    "for",        "in",        "while",    "repeat",
    "until",    "switch",  "case",       "default",   "break",    "continue",
    "try",      "catch",   "finally",    "throw",     "return",   "selfReturn",
    "with",     "as",      "local",      "global",    "variable", "const",
    "void",     "int",     "integer",    "float",     "string",   "str",
    "bool",     "boolean", "table",      "color",     "import",   "pyimport",
    "from",     "delay",   "true",       "false",     "null",     "and",
    "or",       "not",     "band",       "bor",       "bxor",     "bnot",
    "lshift",   "rshift",  "do",         "then",      nullptr};

static const char* const kOlitinBuiltins[] = {
    "print",     "input",       "richPrint",   "richInput", "richFormat",
    "wait",      "type",        "isinstance",  "tostring",  "toint",
    "tofloat",   "tobool",      "len",         "pairs",     "ipairs",
    "range",     "error",       "richError",   "warn",      "richWarn",
    "assert",    "require",     "math",        "table",     "string",
    "color",     "Color3",      "io",          "task",      "bit32",
    "chrono",    "json",        "fs",          "tagger",    "decay",
    "signal",    "coroutine",   "flow",
    "glide",     "Glide",       "space3d",     "Vec3",      "Vec2",
    "Mesh",      "Scene",       "Object3D",    "Camera",    "Material",
    "Texture",   "Skybox",      "Sound",       "Weld",      "Link",
    "Bone",      "MouseBehavior", "UIListLayout", "UIGridLayout", "UICorner",
    "UIStroke",  "UIShadow",    "UIPadding",   "UIGradient","UIScale",
    "BillboardGui", "ParticleEmitter2D", "ParticleEmitter3D", nullptr};

static const char* const kBlockOpeners[] = {
    "function", "class",  "if",   "elseif", "else",    "for",  "while",
    "repeat",   "switch", "case", "default","try",     "catch","finally",
    "task",     nullptr};

// ---------------------------------------------------------------------------
// Yardımcılar
// ---------------------------------------------------------------------------

static void load_css(GtkCssProvider* provider, const char* css) {
#if GTK_CHECK_VERSION(4, 12, 0)
  gtk_css_provider_load_from_string(provider, css);
#else
  gtk_css_provider_load_from_data(provider, css, -1);
#endif
}

static void cairo_rounded_rect(cairo_t* cr, double x, double y, double w,
                               double h, double r) {
  double rr = std::min(r, std::min(w, h) * 0.5);
  cairo_new_sub_path(cr);
  cairo_arc(cr, x + w - rr, y + rr, rr, -G_PI / 2.0, 0.0);
  cairo_arc(cr, x + w - rr, y + h - rr, rr, 0.0, G_PI / 2.0);
  cairo_arc(cr, x + rr, y + h - rr, rr, G_PI / 2.0, G_PI);
  cairo_arc(cr, x + rr, y + rr, rr, G_PI, 3.0 * G_PI / 2.0);
  cairo_close_path(cr);
}

static std::string to_lower_copy(const std::string& input) {
  std::string out = input;
  for (char& ch : out) {
    ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  }
  return out;
}

static std::string trim_copy(const std::string& s) {
  size_t a = 0;
  while (a < s.size() && std::isspace(static_cast<unsigned char>(s[a]))) ++a;
  size_t b = s.size();
  while (b > a && std::isspace(static_cast<unsigned char>(s[b - 1]))) --b;
  return s.substr(a, b - a);
}

static std::string format_compact_bytes(uint64_t bytes) {
  char buf[32];
  if (bytes < 1024) {
    g_snprintf(buf, sizeof(buf), "%lluB",
               static_cast<unsigned long long>(bytes));
  } else if (bytes < 1024 * 1024) {
    g_snprintf(buf, sizeof(buf), "%.1fK", bytes / 1024.0);
  } else {
    g_snprintf(buf, sizeof(buf), "%.1fM", bytes / (1024.0 * 1024.0));
  }
  return buf;
}

static bool word_in_list(const std::string& word, const char* const* list) {
  for (int i = 0; list[i]; ++i) {
    if (word == list[i]) return true;
  }
  return false;
}

static bool is_supported_source_file(const char* name, bool show_all) {
  if (!name || name[0] == '.') return false;
  if (show_all) return true;
  return g_str_has_suffix(name, ".oli") || g_str_has_suffix(name, ".olitin");
}

static std::string get_executable_dir() {
#ifdef _WIN32
  wchar_t wbuf[32768];
  DWORD len = GetModuleFileNameW(nullptr, wbuf, 32768);
  if (len > 0 && len < 32768) {
    char* utf8 = g_utf16_to_utf8(reinterpret_cast<const gunichar2*>(wbuf),
                                 static_cast<glong>(len), nullptr, nullptr,
                                 nullptr);
    if (utf8) {
      char* dir = g_path_get_dirname(utf8);
      std::string out(dir ? dir : "");
      g_free(dir);
      g_free(utf8);
      return out;
    }
  }
  return "";
#elif defined(__APPLE__)
  uint32_t size = 0;
  _NSGetExecutablePath(nullptr, &size);
  if (size > 0) {
    std::vector<char> buf(size + 1, 0);
    if (_NSGetExecutablePath(buf.data(), &size) == 0) {
      char* dir = g_path_get_dirname(buf.data());
      std::string out(dir ? dir : "");
      g_free(dir);
      return out;
    }
  }
  return "";
#else
  GError* err = nullptr;
  char* exe = g_file_read_link("/proc/self/exe", &err);
  g_clear_error(&err);
  if (exe) {
    char* dir = g_path_get_dirname(exe);
    std::string out(dir ? dir : "");
    g_free(dir);
    g_free(exe);
    return out;
  }
  return "";
#endif
}

static std::string find_logo_path() {
  const char* local_names[] = {
      "olitin_icon_128.png",
      "olitin_logo.png",
  };
  for (const char* nm : local_names) {
    if (g_file_test(nm, G_FILE_TEST_IS_REGULAR)) {
      return nm;
    }
  }
  std::string dir = get_executable_dir();
  if (!dir.empty()) {
    const char* rels[] = {
        "olitin_icon_128.png",
        "../olitin_icon_128.png",
        "../assets/olitin_icon_128.png",
        "../../assets/olitin_icon_128.png",
        "../Resources/olitin_icon_128.png",
        "olitin_logo.png",
        "../olitin_logo.png",
        "../assets/olitin_logo.png",
        "../../assets/olitin_logo.png",
        "../Resources/olitin_logo.png",
    };
    for (const char* rel : rels) {
      char* cand = g_build_filename(dir.c_str(), rel, nullptr);
      bool ok = g_file_test(cand, G_FILE_TEST_IS_REGULAR);
      if (ok) {
        std::string found(cand);
        g_free(cand);
        return found;
      }
      g_free(cand);
    }
  }
  return "";
}

static GdkTexture* get_olitin_icon_texture(int target_px = 32) {
  static std::string cached_path;
  static bool path_checked = false;
  if (!path_checked) {
    path_checked = true;
    cached_path = find_logo_path();
  }
  if (cached_path.empty()) return nullptr;

  // Cache scaled textures by requested pixel size (avoids GtkPicture 128px natural-size expansion)
  struct SizedTex {
    int px;
    GdkTexture* tex;
  };
  static std::vector<SizedTex> cache;
  for (const auto& entry : cache) {
    if (entry.px == target_px) return entry.tex;
  }

  GError* err = nullptr;
  GdkTexture* tex = nullptr;
  int load_px = std::max(16, target_px * 2);  // crisp 2x HiDPI scaling
  GdkPixbuf* pb = gdk_pixbuf_new_from_file_at_scale(
      cached_path.c_str(), load_px, load_px, TRUE, &err);
  g_clear_error(&err);
  if (pb) {
    G_GNUC_BEGIN_IGNORE_DEPRECATIONS
    tex = gdk_texture_new_for_pixbuf(pb);
    G_GNUC_END_IGNORE_DEPRECATIONS
    g_object_unref(pb);
  } else {
    tex = gdk_texture_new_from_filename(cached_path.c_str(), &err);
    g_clear_error(&err);
  }
  if (tex) {
    cache.push_back({target_px, tex});
  }
  return tex;
}

static GtkWidget* make_olitin_icon_widget(int size_px,
                                          const char* fallback_icon = "text-x-script-symbolic") {
  GdkTexture* tex = get_olitin_icon_texture(size_px);
  GtkWidget* img = nullptr;
  if (tex) {
    img = gtk_image_new_from_paintable(GDK_PAINTABLE(tex));
  } else {
    img = gtk_image_new_from_icon_name(fallback_icon);
  }
  gtk_image_set_pixel_size(GTK_IMAGE(img), size_px);
  gtk_widget_set_size_request(img, size_px, size_px);
  gtk_widget_set_halign(img, GTK_ALIGN_CENTER);
  gtk_widget_set_valign(img, GTK_ALIGN_CENTER);
  gtk_widget_set_hexpand(img, FALSE);
  gtk_widget_set_vexpand(img, FALSE);
  return img;
}

static std::string buffer_text(GtkTextBuffer* buffer) {
  if (!buffer) return "";
  GtkTextIter start, end;
  gtk_text_buffer_get_bounds(buffer, &start, &end);
  char* text = gtk_text_buffer_get_text(buffer, &start, &end, FALSE);
  std::string result(text ? text : "");
  g_free(text);
  return result;
}

static void set_status_tone(IdeState* state, const char* tone_class) {
  const char* classes[] = {"dot-idle", "dot-run", "dot-ok", "dot-err",
                           "dot-warn"};
  for (const char* cls : classes) {
    gtk_widget_remove_css_class(state->status_dot, cls);
    gtk_widget_remove_css_class(state->console_dot, cls);
  }
  gtk_widget_add_css_class(state->status_dot, tone_class);
  gtk_widget_add_css_class(state->console_dot, tone_class);
}

static void set_status(IdeState* state, const char* text,
                       const char* tone_class = "dot-idle") {
  if (!state || state->shutting_down) return;
  gchar* valid_text = g_utf8_make_valid(text ? text : "", -1);
  gtk_label_set_text(GTK_LABEL(state->status_label), valid_text);
  g_free(valid_text);
  set_status_tone(state, tone_class);
}

static void set_exec_meta(IdeState* state, const std::string& text,
                          const char* badge_class) {
  const char* classes[] = {"meta-idle", "meta-ok", "meta-err", "meta-warn"};
  for (const char* cls : classes) {
    gtk_widget_remove_css_class(state->exec_meta_badge, cls);
  }
  if (!text.empty()) {
    gtk_widget_add_css_class(state->exec_meta_badge, badge_class);
    gtk_label_set_text(GTK_LABEL(state->exec_meta_badge), text.c_str());
    gtk_widget_set_visible(state->exec_meta_badge, TRUE);
  } else {
    gtk_widget_set_visible(state->exec_meta_badge, FALSE);
  }
}

static void setup_output_tags(GtkTextBuffer* buffer) {
  gtk_text_buffer_create_tag(buffer, "cmd", "foreground", "#22d3ee", "weight",
                             PANGO_WEIGHT_BOLD, nullptr);
  gtk_text_buffer_create_tag(buffer, "stdout", "foreground", "#d1fae5",
                             nullptr);
  gtk_text_buffer_create_tag(buffer, "stderr", "foreground", "#fda4af",
                             nullptr);
  gtk_text_buffer_create_tag(buffer, "warn_out", "foreground", "#fde047",
                             nullptr);
  gtk_text_buffer_create_tag(buffer, "trace_out", "foreground", "#93c5fd",
                             nullptr);
  gtk_text_buffer_create_tag(buffer, "meta", "foreground", "#94a3b8", nullptr);
  gtk_text_buffer_create_tag(buffer, "ok", "foreground", "#34d399", "weight",
                             PANGO_WEIGHT_BOLD, nullptr);
}

static std::string ansi_sgr_color_hex(int code) {
  switch (code) {
    case 30: case 40: return "#334155";
    case 31: case 41: return "#f87171";
    case 32: case 42: return "#4ade80";
    case 33: case 43: return "#fde047";
    case 34: case 44: return "#60a5fa";
    case 35: case 45: return "#c084fc";
    case 36: case 46: return "#22d3ee";
    case 37: case 47: return "#e2e8f0";
    case 90: case 100: return "#94a3b8";
    case 91: case 101: return "#fca5a5";
    case 92: case 102: return "#86efac";
    case 93: case 103: return "#fef08a";
    case 94: case 104: return "#93c5fd";
    case 95: case 105: return "#d8b4fe";
    case 96: case 106: return "#67e8f9";
    case 97: case 107: return "#ffffff";
    default: return "";
  }
}

static std::string ansi_256_to_hex(int idx) {
  static const char* kStd16[16] = {
      "#1e293b", "#ef4444", "#22c55e", "#eab308", "#3b82f6", "#a855f7",
      "#06b6d4", "#e2e8f0", "#64748b", "#f87171", "#4ade80", "#fde047",
      "#60a5fa", "#c084fc", "#22d3ee", "#ffffff"};
  if (idx < 0) idx = 0;
  if (idx < 16) return kStd16[idx];
  int r = 0, g = 0, b = 0;
  if (idx < 232) {
    int n = idx - 16;
    static const int kCube[6] = {0, 95, 135, 175, 215, 255};
    r = kCube[(n / 36) % 6];
    g = kCube[(n / 6) % 6];
    b = kCube[n % 6];
  } else {
    int v = 8 + (idx - 232) * 10;
    if (v > 255) v = 255;
    r = g = b = v;
  }
  char buf[16];
  g_snprintf(buf, sizeof(buf), "#%02x%02x%02x", r, g, b);
  return std::string(buf);
}

static GtkTextTag* get_or_create_ansi_tag(GtkTextBuffer* buffer,
                                          const std::string& fg,
                                          const std::string& bg,
                                          bool bold, bool dim, bool italic,
                                          bool underline, bool strike) {
  std::string key = "ansi_" + fg + "_" + bg +
                    (bold ? "_B" : "") + (dim ? "_D" : "") +
                    (italic ? "_I" : "") + (underline ? "_U" : "") +
                    (strike ? "_S" : "");
  GtkTextTagTable* tbl = gtk_text_buffer_get_tag_table(buffer);
  GtkTextTag* tag = gtk_text_tag_table_lookup(tbl, key.c_str());
  if (tag) return tag;
  tag = gtk_text_buffer_create_tag(buffer, key.c_str(), nullptr);
  if (!fg.empty()) g_object_set(tag, "foreground", fg.c_str(), nullptr);
  if (!bg.empty()) g_object_set(tag, "background", bg.c_str(), nullptr);
  if (bold) g_object_set(tag, "weight", PANGO_WEIGHT_BOLD, nullptr);
  if (dim) g_object_set(tag, "foreground", fg.empty() ? "#94a3b8" : fg.c_str(), nullptr);
  if (italic) g_object_set(tag, "style", PANGO_STYLE_ITALIC, nullptr);
  if (underline) g_object_set(tag, "underline", PANGO_UNDERLINE_SINGLE, nullptr);
  if (strike) g_object_set(tag, "strikethrough", TRUE, nullptr);
  return tag;
}

static void insert_ansi_styled_output(GtkTextBuffer* buffer,
                                      const std::string& raw,
                                      const char* default_tag) {
  GtkTextIter end;
  // Fast path: plain text with no ESC (\x1b) sequence — style [WARN] & Stack trace lines cleanly
  if (raw.find('\x1b') == std::string::npos) {
    if (default_tag && std::string(default_tag) == "stderr") {
      size_t pos = 0;
      while (pos < raw.size()) {
        size_t nl = raw.find('\n', pos);
        size_t len = (nl == std::string::npos) ? (raw.size() - pos) : (nl - pos + 1);
        std::string chunk = raw.substr(pos, len);
        const char* line_tag = default_tag;
        if (chunk.find("[WARN]") != std::string::npos ||
            chunk.find("[Olitin warning]") != std::string::npos) {
          line_tag = "warn_out";
        } else if (chunk.rfind("  at ", 0) == 0 ||
                   chunk.rfind("Stack trace", 0) == 0) {
          line_tag = "trace_out";
        }
        gtk_text_buffer_get_end_iter(buffer, &end);
        gtk_text_buffer_insert_with_tags_by_name(buffer, &end, chunk.c_str(),
                                                 static_cast<gint>(chunk.size()),
                                                 line_tag, nullptr);
        pos += len;
      }
      return;
    }
    gtk_text_buffer_get_end_iter(buffer, &end);
    if (default_tag) {
      gtk_text_buffer_insert_with_tags_by_name(buffer, &end, raw.c_str(),
                                               static_cast<gint>(raw.size()),
                                               default_tag, nullptr);
    } else {
      gtk_text_buffer_insert(buffer, &end, raw.c_str(), static_cast<gint>(raw.size()));
    }
    return;
  }

  std::string fg, bg;
  bool bold = false, dim = false, italic = false, underline = false, strike = false;
  auto emit_seg = [&](const std::string& seg) {
    if (seg.empty()) return;
    gtk_text_buffer_get_end_iter(buffer, &end);
    bool has_custom = !fg.empty() || !bg.empty() || bold || dim || italic || underline || strike;
    if (has_custom) {
      GtkTextTag* t = get_or_create_ansi_tag(buffer, fg, bg, bold, dim, italic, underline, strike);
      gtk_text_buffer_insert_with_tags(buffer, &end, seg.c_str(),
                                       static_cast<gint>(seg.size()), t, nullptr);
    } else if (default_tag) {
      const char* tag_use = default_tag;
      if (std::string(default_tag) == "stderr" &&
          (seg.rfind("  at ", 0) == 0 || seg.rfind("Stack trace", 0) == 0)) {
        tag_use = "trace_out";
      }
      gtk_text_buffer_insert_with_tags_by_name(buffer, &end, seg.c_str(),
                                               static_cast<gint>(seg.size()),
                                               tag_use, nullptr);
    } else {
      gtk_text_buffer_insert(buffer, &end, seg.c_str(), static_cast<gint>(seg.size()));
    }
  };

  size_t i = 0, n = raw.size();
  std::string buf;
  while (i < n) {
    if (raw[i] == '\x1b' && i + 1 < n && raw[i + 1] == '[') {
      emit_seg(buf);
      buf.clear();
      size_t j = i + 2;
      while (j < n && (std::isdigit(static_cast<unsigned char>(raw[j])) || raw[j] == ';')) {
        ++j;
      }
      if (j < n && raw[j] == 'm') {
        std::string params = raw.substr(i + 2, j - (i + 2));
        std::vector<int> codes;
        if (params.empty()) {
          codes.push_back(0);
        } else {
          size_t p = 0;
          while (p <= params.size()) {
            size_t sc = params.find(';', p);
            std::string part = (sc == std::string::npos) ? params.substr(p) : params.substr(p, sc - p);
            codes.push_back(part.empty() ? 0 : std::atoi(part.c_str()));
            if (sc == std::string::npos) break;
            p = sc + 1;
          }
        }
        for (size_t k = 0; k < codes.size(); ++k) {
          int c = codes[k];
          if (c == 0) {
            fg.clear(); bg.clear();
            bold = dim = italic = underline = strike = false;
          } else if (c == 1) { bold = true; }
          else if (c == 2) { dim = true; }
          else if (c == 3) { italic = true; }
          else if (c == 4) { underline = true; }
          else if (c == 9) { strike = true; }
          else if (c == 22) { bold = false; dim = false; }
          else if (c == 23) { italic = false; }
          else if (c == 24) { underline = false; }
          else if (c == 29) { strike = false; }
          else if (c == 39) { fg.clear(); }
          else if (c == 49) { bg.clear(); }
          else if ((c >= 30 && c <= 37) || (c >= 90 && c <= 97)) {
            fg = ansi_sgr_color_hex(c);
          } else if ((c >= 40 && c <= 47) || (c >= 100 && c <= 107)) {
            bg = ansi_sgr_color_hex(c);
          } else if ((c == 38 || c == 48) && k + 1 < codes.size()) {
            bool is_fg = (c == 38);
            if (codes[k + 1] == 2 && k + 4 < codes.size()) {
              int r = std::max(0, std::min(255, codes[k + 2]));
              int g = std::max(0, std::min(255, codes[k + 3]));
              int b = std::max(0, std::min(255, codes[k + 4]));
              char hx[16];
              g_snprintf(hx, sizeof(hx), "#%02x%02x%02x", r, g, b);
              if (is_fg) fg = hx; else bg = hx;
              k += 4;
            } else if (codes[k + 1] == 5 && k + 2 < codes.size()) {
              std::string hx = ansi_256_to_hex(codes[k + 2]);
              if (is_fg) fg = hx; else bg = hx;
              k += 2;
            }
          }
        }
        i = j + 1;
        continue;
      }
      i = (j < n) ? (j + 1) : n;
      continue;
    }
    buf.push_back(raw[i]);
    ++i;
  }
  emit_seg(buf);
}

static void append_output(IdeState* state, const std::string& text,
                          const char* tag_name = "stdout") {
  if (!state || state->shutting_down) return;
  GtkTextBuffer* buffer =
      gtk_text_view_get_buffer(GTK_TEXT_VIEW(state->output_view));
  gchar* valid = g_utf8_make_valid(text.c_str(), -1);
  insert_ansi_styled_output(buffer, std::string(valid ? valid : ""), tag_name);
  g_free(valid);

  GtkTextIter end;
  gtk_text_buffer_get_end_iter(buffer, &end);
  GtkTextMark* mark = gtk_text_buffer_create_mark(buffer, nullptr, &end, FALSE);
  gtk_text_view_scroll_mark_onscreen(GTK_TEXT_VIEW(state->output_view), mark);
  gtk_text_buffer_delete_mark(buffer, mark);
}

static void set_output(IdeState* state, const std::string& text,
                       const char* tag_name = "meta") {
  if (!state || state->shutting_down) return;
  GtkTextBuffer* buffer =
      gtk_text_view_get_buffer(GTK_TEXT_VIEW(state->output_view));
  gtk_text_buffer_set_text(buffer, "", 0);
  if (!text.empty()) append_output(state, text, tag_name);
}

static GtkWidget* make_action_btn(const char* icon_name, const char* title,
                                  const char* tooltip, const char* css_class) {
  GtkWidget* button = gtk_button_new();
  GtkWidget* box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  GtkWidget* icon = gtk_image_new_from_icon_name(icon_name);
  gtk_image_set_pixel_size(GTK_IMAGE(icon), 14);
  gtk_box_append(GTK_BOX(box), icon);
  if (title && *title) {
    GtkWidget* label = gtk_label_new(title);
    gtk_box_append(GTK_BOX(box), label);
  }
  gtk_button_set_child(GTK_BUTTON(button), box);
  if (tooltip) gtk_widget_set_tooltip_text(button, tooltip);
  if (css_class) gtk_widget_add_css_class(button, css_class);
  return button;
}

static GtkWidget* make_icon_button(const char* icon_name, const char* tooltip,
                                   const char* css_class = "rail-btn") {
  GtkWidget* button = gtk_button_new_from_icon_name(icon_name);
  gtk_widget_set_tooltip_text(button, tooltip);
  gtk_widget_add_css_class(button, css_class);
  return button;
}

static void update_font_css(IdeState* state) {
  std::string css = "textview.code-editor { font-size: " +
                    std::to_string(state->font_pt) + "pt; }\n";
  load_css(state->font_css, css.c_str());
  std::string z = std::to_string(state->font_pt) + "pt";
  if (state->zoom_label) gtk_label_set_text(GTK_LABEL(state->zoom_label), z.c_str());
  if (state->crumb_zoom_label) {
    gtk_label_set_text(GTK_LABEL(state->crumb_zoom_label), z.c_str());
  }
}

static bool is_en(const IdeState* state) {
  return state && state->language == "en";
}

static const char* tr(const IdeState* state, const char* turkish,
                      const char* english) {
  return is_en(state) ? english : turkish;
}

static void update_breadcrumbs(IdeState* state) {
  if (!state || state->shutting_down) return;
  if (state->project_folder) {
    char* base = g_path_get_basename(state->project_folder);
    gtk_label_set_text(GTK_LABEL(state->crumb_project),
                       base ? base : state->project_folder);
    g_free(base);
  } else {
    gtk_label_set_text(GTK_LABEL(state->crumb_project), tr(state, "Çalışma Alanı", "Workspace"));
  }

  if (state->active_tab) {
    const char* fn = state->active_tab->display_name
                         ? state->active_tab->display_name
                         : "untitled.oli";
    gtk_label_set_text(GTK_LABEL(state->crumb_file), fn);
    gtk_label_set_text(GTK_LABEL(state->header_file_badge), fn);
    gtk_widget_set_visible(state->header_dirty_dot,
                           state->active_tab->dirty ? TRUE : FALSE);
  }
}

// ---------------------------------------------------------------------------
// Sözdizimi Vurgulama + Minimap Önbelleği + Satır Numarası Kanalı
// ---------------------------------------------------------------------------

static bool is_valid_hex_color(const std::string& s) {
  if (s.size() != 7 || s[0] != '#') return false;
  for (size_t i = 1; i < 7; ++i) {
    if (!std::isxdigit(static_cast<unsigned char>(s[i]))) return false;
  }
  return true;
}

static std::string studio_config_file(const char* filename) {
  char* dir = g_build_filename(g_get_user_data_dir(), "olitin-studio", nullptr);
  g_mkdir_with_parents(dir, 0700);
  char* p = g_build_filename(dir, filename, nullptr);
  std::string out(p ? p : "");
  g_free(p);
  g_free(dir);
  return out;
}

static void capture_live_window_state(IdeState* state) {
  if (!state || !state->window) return;
  bool is_max = gtk_window_is_maximized(GTK_WINDOW(state->window)) != FALSE;
  state->win_maximized = is_max;
  if (!is_max) {
    int w = gtk_widget_get_width(state->window);
    int h = gtk_widget_get_height(state->window);
    if (w >= 640 && h >= 420) {
      state->win_width = w;
      state->win_height = h;
    }
  }
  if (state->main_paned && state->sidebar_visible) {
    int p = gtk_paned_get_position(GTK_PANED(state->main_paned));
    if (p >= 160 && p <= 900) state->sidebar_paned_pos = p;
  }
  if (state->center_paned && state->console_visible) {
    int p = gtk_paned_get_position(GTK_PANED(state->center_paned));
    if (p >= 160 && p <= 2000) state->console_paned_pos = p;
  }
}

static void save_settings_to_disk(const IdeState* state) {
  if (!state) return;
  GKeyFile* kf = g_key_file_new();
  g_key_file_set_string(kf, "Settings", "language", state->language.c_str());
  g_key_file_set_boolean(kf, "Settings", "live_diagnostics",
                         state->live_diagnostics ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "restore_session",
                         state->restore_session ? TRUE : FALSE);
  g_key_file_set_integer(kf, "Settings", "font_pt", state->font_pt);
  g_key_file_set_boolean(kf, "Settings", "word_wrap",
                         state->word_wrap ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "minimap_visible",
                         state->minimap_visible ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "sidebar_visible",
                         state->sidebar_visible ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "console_visible",
                         state->console_visible ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "zen_mode",
                         state->zen_mode ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "prev_sidebar_before_zen",
                         state->prev_sidebar_before_zen ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "prev_console_before_zen",
                         state->prev_console_before_zen ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "show_all_files",
                         state->show_all_files ? TRUE : FALSE);
  g_key_file_set_boolean(kf, "Settings", "showing_problems",
                         state->showing_problems ? TRUE : FALSE);
  g_key_file_set_integer(kf, "Window", "width", state->win_width);
  g_key_file_set_integer(kf, "Window", "height", state->win_height);
  g_key_file_set_boolean(kf, "Window", "maximized",
                         state->win_maximized ? TRUE : FALSE);
  g_key_file_set_integer(kf, "Window", "sidebar_paned_pos",
                         state->sidebar_paned_pos);
  g_key_file_set_integer(kf, "Window", "console_paned_pos",
                         state->console_paned_pos);
  std::string path = studio_config_file("settings.ini");
  g_key_file_save_to_file(kf, path.c_str(), nullptr);
  g_key_file_free(kf);
}

static void load_settings_from_disk(IdeState* state) {
  if (!state) return;
  std::string path = studio_config_file("settings.ini");
  if (!g_file_test(path.c_str(), G_FILE_TEST_IS_REGULAR)) return;
  GKeyFile* kf = g_key_file_new();
  if (g_key_file_load_from_file(kf, path.c_str(), G_KEY_FILE_NONE, nullptr)) {
    char* lang = g_key_file_get_string(kf, "Settings", "language", nullptr);
    if (lang) {
      if (g_str_equal(lang, "en") || g_str_equal(lang, "tr")) {
        state->language = lang;
      }
      g_free(lang);
    }
    GError* err = nullptr;
    auto read_bool = [&](const char* grp, const char* key, bool& dst) {
      gboolean b = g_key_file_get_boolean(kf, grp, key, &err);
      if (!err) dst = (b != FALSE);
      g_clear_error(&err);
    };
    auto read_int = [&](const char* grp, const char* key, int& dst, int lo, int hi) {
      int v = g_key_file_get_integer(kf, grp, key, &err);
      if (!err && v >= lo && v <= hi) dst = v;
      g_clear_error(&err);
    };

    read_bool("Settings", "live_diagnostics", state->live_diagnostics);
    read_bool("Settings", "restore_session", state->restore_session);
    read_int("Settings", "font_pt", state->font_pt, 8, 28);
    read_bool("Settings", "word_wrap", state->word_wrap);
    read_bool("Settings", "minimap_visible", state->minimap_visible);
    read_bool("Settings", "sidebar_visible", state->sidebar_visible);
    read_bool("Settings", "console_visible", state->console_visible);
    read_bool("Settings", "zen_mode", state->zen_mode);
    read_bool("Settings", "prev_sidebar_before_zen", state->prev_sidebar_before_zen);
    read_bool("Settings", "prev_console_before_zen", state->prev_console_before_zen);
    read_bool("Settings", "show_all_files", state->show_all_files);
    read_bool("Settings", "showing_problems", state->showing_problems);

    if (state->zen_mode) {
      state->sidebar_visible = false;
      state->console_visible = false;
    }

    read_int("Window", "width", state->win_width, 640, 7680);
    read_int("Window", "height", state->win_height, 420, 4320);
    read_bool("Window", "maximized", state->win_maximized);
    read_int("Window", "sidebar_paned_pos", state->sidebar_paned_pos, 160, 900);
    read_int("Window", "console_paned_pos", state->console_paned_pos, 160, 2000);
  }
  g_key_file_free(kf);
}

static void save_session_to_disk(const IdeState* state) {
  if (!state) return;
  GKeyFile* kf = g_key_file_new();
  g_key_file_set_string(kf, "Session", "project_folder",
                        state->project_folder ? state->project_folder : "");
  std::vector<const char*> open_paths;
  std::string active_path;
  int cur_line = 1, cur_col = 1;
  for (EditorTab* tab : state->tabs) {
    if (tab && tab->file_path && *tab->file_path) {
      open_paths.push_back(tab->file_path);
      if (tab == state->active_tab) {
        active_path = tab->file_path;
        if (tab->buffer) {
          GtkTextIter it;
          gtk_text_buffer_get_iter_at_mark(tab->buffer, &it,
                                           gtk_text_buffer_get_insert(tab->buffer));
          cur_line = gtk_text_iter_get_line(&it) + 1;
          cur_col = gtk_text_iter_get_line_offset(&it) + 1;
        }
      }
    }
  }
  if (!open_paths.empty()) {
    g_key_file_set_string_list(kf, "Session", "open_files", open_paths.data(),
                               open_paths.size());
  }
  g_key_file_set_string(kf, "Session", "active_file", active_path.c_str());
  g_key_file_set_integer(kf, "Session", "active_cursor_line", cur_line);
  g_key_file_set_integer(kf, "Session", "active_cursor_col", cur_col);

  std::vector<const char*> exp_paths;
  for (const auto& d : state->expanded_dirs) {
    exp_paths.push_back(d.c_str());
  }
  if (!exp_paths.empty()) {
    g_key_file_set_string_list(kf, "Session", "expanded_dirs", exp_paths.data(),
                               exp_paths.size());
  }

  std::string path = studio_config_file("session.ini");
  g_key_file_save_to_file(kf, path.c_str(), nullptr);
  g_key_file_free(kf);
}

static std::string theme_config_path() {
  char* dir = g_build_filename(g_get_user_data_dir(), "olitin-studio", nullptr);
  g_mkdir_with_parents(dir, 0700);
  char* p = g_build_filename(dir, "theme.ini", nullptr);
  std::string out(p ? p : "");
  g_free(p);
  g_free(dir);
  return out;
}

static void save_theme_to_disk(const ThemeColors& t) {
  GKeyFile* kf = g_key_file_new();
  g_key_file_set_string(kf, "Theme", "name", t.name.c_str());
  g_key_file_set_string(kf, "Theme", "editor_bg", t.editor_bg.c_str());
  g_key_file_set_string(kf, "Theme", "editor_fg", t.editor_fg.c_str());
  g_key_file_set_string(kf, "Theme", "current_line", t.current_line.c_str());
  g_key_file_set_string(kf, "Theme", "accent", t.accent.c_str());
  g_key_file_set_string(kf, "Theme", "keyword", t.keyword.c_str());
  g_key_file_set_string(kf, "Theme", "builtin", t.builtin.c_str());
  g_key_file_set_string(kf, "Theme", "func", t.func.c_str());
  g_key_file_set_string(kf, "Theme", "type", t.type.c_str());
  g_key_file_set_string(kf, "Theme", "str", t.str.c_str());
  g_key_file_set_string(kf, "Theme", "comment", t.comment.c_str());
  g_key_file_set_string(kf, "Theme", "number", t.number.c_str());
  g_key_file_set_string(kf, "Theme", "op", t.op.c_str());
  g_key_file_set_string(kf, "Theme", "bracket", t.bracket.c_str());
  g_key_file_set_string(kf, "Theme", "tag", t.tag.c_str());
  std::string path = theme_config_path();
  g_key_file_save_to_file(kf, path.c_str(), nullptr);
  g_key_file_free(kf);
}

static void load_theme_from_disk(ThemeColors& t) {
  std::string path = theme_config_path();
  if (!g_file_test(path.c_str(), G_FILE_TEST_IS_REGULAR)) return;
  GKeyFile* kf = g_key_file_new();
  if (g_key_file_load_from_file(kf, path.c_str(), G_KEY_FILE_NONE, nullptr)) {
    auto read_col = [&](const char* key, std::string& dst) {
      char* val = g_key_file_get_string(kf, "Theme", key, nullptr);
      if (val) {
        std::string s(val);
        g_free(val);
        if (is_valid_hex_color(s)) dst = s;
      }
    };
    char* nm = g_key_file_get_string(kf, "Theme", "name", nullptr);
    if (nm) { t.name = nm; g_free(nm); }
    read_col("editor_bg", t.editor_bg);
    read_col("editor_fg", t.editor_fg);
    read_col("current_line", t.current_line);
    read_col("accent", t.accent);
    read_col("keyword", t.keyword);
    read_col("builtin", t.builtin);
    read_col("func", t.func);
    read_col("type", t.type);
    read_col("str", t.str);
    read_col("comment", t.comment);
    read_col("number", t.number);
    read_col("op", t.op);
    read_col("bracket", t.bracket);
    read_col("tag", t.tag);
  }
  g_key_file_free(kf);
}

static void apply_theme_to_buffer(GtkTextBuffer* buffer, const ThemeColors& t) {
  if (!buffer) return;
  GtkTextTagTable* tbl = gtk_text_buffer_get_tag_table(buffer);
  auto set_fg = [&](const char* tag_name, const std::string& col) {
    if (GtkTextTag* tg = gtk_text_tag_table_lookup(tbl, tag_name)) {
      g_object_set(tg, "foreground", col.c_str(), nullptr);
    }
  };
  if (GtkTextTag* cl = gtk_text_tag_table_lookup(tbl, "current_line")) {
    g_object_set(cl, "paragraph-background", t.current_line.c_str(), nullptr);
  }
  set_fg("keyword", t.keyword);
  set_fg("builtin", t.builtin);
  set_fg("func", t.func);
  set_fg("type", t.type);
  set_fg("string", t.str);
  set_fg("comment", t.comment);
  set_fg("number", t.number);
  set_fg("op", t.op);
  set_fg("bracket", t.bracket);
  set_fg("tag", t.tag);
}

static void refresh_palette_swatches(IdeState* state) {
  if (!state || !state->swatch_css) return;
  const ThemeColors& t = state->theme;
  std::vector<std::string> cols = {
      t.editor_bg, t.editor_fg, t.current_line, t.accent, t.keyword,
      t.builtin, t.func, t.type, t.str, t.comment, t.number, t.op, t.tag};
  std::string css;
  for (size_t i = 0; i < cols.size(); ++i) {
    if (is_valid_hex_color(cols[i])) {
      css += ".sw-" + std::to_string(i) + " { background-color: " + cols[i] +
             "; border-radius: 5px; border: 1px solid #334155; }\n";
    }
  }
  load_css(state->swatch_css, css.c_str());
}

static void apply_theme_all(IdeState* state) {
  if (!state) return;
  const ThemeColors& t = state->theme;
  if (state->theme_css) {
    std::string css =
        "textview.code-editor, textview.code-editor text { "
        "background-color: " + t.editor_bg + "; color: " + t.editor_fg +
        "; caret-color: " + t.accent + "; }\n"
        ".brand-studio, .status-runtime, .active-tab .tab-icon, "
        "button.rail-btn.active-rail, button.crumb-chip.active-crumb, "
        ".count-pill, .project-card-icon { color: " + t.accent + "; }\n"
        ".editor-tab.active-tab { border-top-color: " + t.accent + "; }\n"
        "button.rail-btn.active-rail { border-left-color: " + t.accent + "; }\n"
        "entry:focus, searchentry:focus { border-color: " + t.accent + "; }\n";
    load_css(state->theme_css, css.c_str());
  }
  refresh_palette_swatches(state);
  for (EditorTab* tab : state->tabs) {
    apply_theme_to_buffer(tab->buffer, t);
  }
  if (state->line_gutter) gtk_widget_queue_draw(state->line_gutter);
  if (state->minimap) gtk_widget_queue_draw(state->minimap);
}

static void setup_syntax_tags(GtkTextBuffer* buffer, const ThemeColors& t) {
  gtk_text_buffer_create_tag(buffer, "current_line", "paragraph-background",
                             t.current_line.c_str(), nullptr);
  gtk_text_buffer_create_tag(buffer, "search_hit", "background", "#5c3b09",
                             "foreground", "#fde68a", nullptr);
  gtk_text_buffer_create_tag(buffer, "keyword", "foreground", t.keyword.c_str(),
                             "weight", PANGO_WEIGHT_BOLD, nullptr);
  gtk_text_buffer_create_tag(buffer, "builtin", "foreground", t.builtin.c_str(),
                             nullptr);
  gtk_text_buffer_create_tag(buffer, "func", "foreground", t.func.c_str(), nullptr);
  gtk_text_buffer_create_tag(buffer, "type", "foreground", t.type.c_str(), nullptr);
  gtk_text_buffer_create_tag(buffer, "string", "foreground", t.str.c_str(), nullptr);
  gtk_text_buffer_create_tag(buffer, "comment", "foreground", t.comment.c_str(),
                             "style", PANGO_STYLE_ITALIC, nullptr);
  gtk_text_buffer_create_tag(buffer, "number", "foreground", t.number.c_str(), nullptr);
  gtk_text_buffer_create_tag(buffer, "op", "foreground", t.op.c_str(), nullptr);
  gtk_text_buffer_create_tag(buffer, "bracket", "foreground", t.bracket.c_str(),
                             nullptr);
  gtk_text_buffer_create_tag(buffer, "tag", "foreground", t.tag.c_str(),
                             "weight", PANGO_WEIGHT_BOLD, nullptr);
  gtk_text_buffer_create_tag(buffer, "diag_error",
                             "underline", PANGO_UNDERLINE_ERROR,
                             "background", "#3b111c", nullptr);
  gtk_text_buffer_create_tag(buffer, "diag_warn",
                             "underline", PANGO_UNDERLINE_SINGLE,
                             "background", "#352809", nullptr);
  gtk_text_buffer_create_tag(buffer, "deprecated_strike",
                             "strikethrough", TRUE, nullptr);
}

static void update_gutter_width(IdeState* state) {
  if (!state->active_tab || !state->line_gutter) return;
  int lines =
      std::max(1, gtk_text_buffer_get_line_count(state->active_tab->buffer));
  int digits = 1;
  for (int n = lines; n >= 10; n /= 10) ++digits;
  digits = std::max(3, digits);

  PangoContext* ctx = gtk_widget_get_pango_context(state->text_view);
  PangoLayout* layout = pango_layout_new(ctx);
  pango_layout_set_text(layout, "8", -1);
  int cw = 8, ch = 16;
  pango_layout_get_pixel_size(layout, &cw, &ch);
  g_object_unref(layout);

  int target_w = std::max(54, digits * cw + 30);
  if (gtk_drawing_area_get_content_width(GTK_DRAWING_AREA(state->line_gutter)) !=
      target_w) {
    gtk_drawing_area_set_content_width(GTK_DRAWING_AREA(state->line_gutter),
                                       target_w);
  }
}

static void update_cursor_ui(IdeState* state) {
  if (!state->active_tab || state->shutting_down) return;
  GtkTextBuffer* buffer = state->active_tab->buffer;

  GtkTextIter start, end;
  gtk_text_buffer_get_bounds(buffer, &start, &end);
  gtk_text_buffer_remove_tag_by_name(buffer, "current_line", &start, &end);

  GtkTextIter insert_iter;
  gtk_text_buffer_get_iter_at_mark(buffer, &insert_iter,
                                   gtk_text_buffer_get_insert(buffer));
  GtkTextIter line_start = insert_iter;
  gtk_text_iter_set_line_offset(&line_start, 0);
  GtkTextIter line_end = line_start;
  if (!gtk_text_iter_ends_line(&line_end)) {
    gtk_text_iter_forward_to_line_end(&line_end);
  }
  gtk_text_buffer_apply_tag_by_name(buffer, "current_line", &line_start,
                                    &line_end);

  int line = gtk_text_iter_get_line(&insert_iter) + 1;
  int col = gtk_text_iter_get_line_offset(&insert_iter) + 1;
  int total_lines = std::max(1, gtk_text_buffer_get_line_count(buffer));

  char buf[64];
  if (is_en(state)) g_snprintf(buf, sizeof(buf), "Ln %d, Col %d", line, col);
  else g_snprintf(buf, sizeof(buf), "Satır %d, Sütun %d", line, col);
  gtk_label_set_text(GTK_LABEL(state->cursor_label), buf);

  if (is_en(state)) g_snprintf(buf, sizeof(buf), "%d lines", total_lines);
  else g_snprintf(buf, sizeof(buf), "%d satır", total_lines);
  gtk_label_set_text(GTK_LABEL(state->lines_label), buf);

  update_gutter_width(state);
  if (state->line_gutter) gtk_widget_queue_draw(state->line_gutter);
  if (state->minimap && state->minimap_visible) {
    gtk_widget_queue_draw(state->minimap);
  }
}

static bool is_operator_char(char c) {
  return c == '=' || c == '+' || c == '-' || c == '*' || c == '/' ||
         c == '%' || c == '<' || c == '>' || c == '!' || c == '~' ||
         c == ':' || c == '&' || c == '^';
}

static void rehighlight_tab(IdeState* state, EditorTab* tab) {
  if (!tab || !tab->buffer) return;
  GtkTextBuffer* buffer = tab->buffer;
  GtkTextIter start, end;
  gtk_text_buffer_get_bounds(buffer, &start, &end);

  for (int i = 0; kSyntaxTags[i]; ++i) {
    gtk_text_buffer_remove_tag_by_name(buffer, kSyntaxTags[i], &start, &end);
  }

  tab->minimap_lines.clear();
  tab->minimap_lines.emplace_back();
  tab->block_lines.clear();
  tab->block_lines.push_back(false);

  gchar* text = gtk_text_buffer_get_text(buffer, &start, &end, FALSE);
  if (!text) return;

  const gchar* cursor = text;
  gint char_pos = 0;
  auto char_offset = [&](const gchar* ptr) -> gint {
    if (ptr > cursor) {
      char_pos += static_cast<gint>(g_utf8_strlen(cursor, ptr - cursor));
      cursor = ptr;
    }
    return char_pos;
  };

  auto apply_span = [&](const char* tag, const gchar* s, const gchar* e) {
    gint so = char_offset(s);
    gint eo = char_offset(e);
    if (eo <= so) return;
    GtkTextIter a, b;
    gtk_text_buffer_get_iter_at_offset(buffer, &a, so);
    gtk_text_buffer_get_iter_at_offset(buffer, &b, eo);
    gtk_text_buffer_apply_tag_by_name(buffer, tag, &a, &b);
  };

  int cur_line = 0;
  int cur_col = 0;
  bool line_first_word_seen = false;

  auto push_seg = [&](int line, int col, int len, uint8_t kind) {
    if (len <= 0) return;
    while (static_cast<int>(tab->minimap_lines.size()) <= line) {
      tab->minimap_lines.emplace_back();
      tab->block_lines.push_back(false);
    }
    tab->minimap_lines[line].push_back({col, len, kind});
  };

  const gchar* p = text;
  while (*p) {
    if (*p == '\n') {
      ++cur_line;
      cur_col = 0;
      line_first_word_seen = false;
      tab->minimap_lines.emplace_back();
      tab->block_lines.push_back(false);
      ++p;
      continue;
    }
    if (*p == ' ') {
      ++cur_col;
      ++p;
      continue;
    }
    if (*p == '\t') {
      cur_col += 4;
      ++p;
      continue;
    }

    // Olitin yorumları: |>...< blok yorum, |? / |! durumsal işaretçi, |... satır yorumu (boşluk gerekmez!)
    if (*p == '|') {
      if (p[1] == '>') {
        const gchar* end_c = p + 2;
        int seg_start = cur_col;
        int seg_line = cur_line;
        while (*end_c) {
          if (*end_c == '<') {
            ++end_c;
            ++cur_col;
            break;
          }
          if (*end_c == '\n') {
            push_seg(seg_line, seg_start, std::max(1, cur_col - seg_start), 6);
            ++cur_line;
            seg_line = cur_line;
            cur_col = 0;
            seg_start = 0;
            tab->minimap_lines.emplace_back();
            tab->block_lines.push_back(false);
            ++end_c;
            continue;
          }
          end_c = g_utf8_next_char(end_c);
          ++cur_col;
        }
        cur_col += 2;
        apply_span("comment", p, end_c);
        push_seg(seg_line, seg_start, std::max(1, cur_col - seg_start), 6);
        p = end_c;
        line_first_word_seen = true;
        continue;
      }
      if (p[1] == '?' || p[1] == '!') {
        const gchar* m_end = p + 2;
        if (*m_end == '>') ++m_end;
        int len = static_cast<int>(m_end - p);
        apply_span("tag", p, m_end);
        push_seg(cur_line, cur_col, len, 1);
        cur_col += len;
        p = m_end;
        continue;
      }
      const gchar* line_end = p;
      while (*line_end && *line_end != '\n') {
        line_end = g_utf8_next_char(line_end);
      }
      int len = static_cast<int>(g_utf8_strlen(p, line_end - p));
      apply_span("comment", p, line_end);
      push_seg(cur_line, cur_col, len, 6);
      cur_col += len;
      p = line_end;
      line_first_word_seen = true;
      continue;
    }

    // @Tag dekoratörleri (@NoNullable, @SCES, @Deprecated, @Override vb.)
    if (*p == '@' && (g_ascii_isalpha(p[1]) || p[1] == '_')) {
      const gchar* t_end = p + 2;
      while (g_ascii_isalnum(*t_end) || *t_end == '_') ++t_end;
      int len = static_cast<int>(t_end - p);
      apply_span("tag", p, t_end);
      push_seg(cur_line, cur_col, len, 4);
      cur_col += len;
      p = t_end;
      continue;
    }

    // String sabitleri
    if (*p == '"' || *p == '\'' || *p == '`') {
      const gchar quote = *p;
      const gchar* q = p + 1;
      int seg_start_col = cur_col;
      int seg_line = cur_line;
      while (*q) {
        if (*q == '\\') {
          q = g_utf8_next_char(q);
          if (*q) q = g_utf8_next_char(q);
          continue;
        }
        if (*q == quote) {
          ++q;
          break;
        }
        if (*q == '\n') {
          if (quote != '`') break;
          push_seg(seg_line, seg_start_col, std::max(2, cur_col - seg_start_col), 5);
          ++cur_line;
          seg_line = cur_line;
          cur_col = 0;
          seg_start_col = 0;
          tab->minimap_lines.emplace_back();
          tab->block_lines.push_back(false);
          ++q;
          continue;
        }
        q = g_utf8_next_char(q);
        ++cur_col;
      }
      cur_col += 2;
      apply_span("string", p, q);
      push_seg(seg_line, seg_start_col, std::max(2, cur_col - seg_start_col), 5);
      p = q;
      line_first_word_seen = true;
      continue;
    }

    // Kısa bildirim zinciri (l v x = 10, l c i v x = 10, g f v y, c s v ad, l fn foo)
    if (!line_first_word_seen && (g_ascii_isalpha(*p) || *p == '_')) {
      auto is_scope_w = [](const std::string& w) {
        return w == "l" || w == "g" || w == "local" || w == "global";
      };
      auto is_const_w = [](const std::string& w) {
        return w == "c" || w == "const";
      };
      auto is_short_type_w = [](const std::string& w) {
        return w == "i" || w == "f" || w == "s" || w == "b" || w == "t" ||
               w == "int" || w == "integer" || w == "float" || w == "string" ||
               w == "str" || w == "bool" || w == "boolean" || w == "table" ||
               w == "color" || w == "void";
      };
      auto is_decl_w = [](const std::string& w) {
        return w == "v" || w == "variable" || w == "fn" || w == "function" ||
               w == "class" || w == "struct" || w == "enum";
      };
      struct TokSpan { const gchar* s; const gchar* e; std::string w; };
      std::vector<TokSpan> chain;
      const gchar* scan = p;
      bool reached_decl = false;
      for (int k = 0; k < 5; ++k) {
        if (!(g_ascii_isalpha(*scan) || *scan == '_')) break;
        const gchar* te = scan + 1;
        while (g_ascii_isalnum(*te) || *te == '_') ++te;
        std::string tw(scan, static_cast<size_t>(te - scan));
        chain.push_back({scan, te, tw});
        if (is_decl_w(tw)) {
          reached_decl = true;
          break;
        }
        if (!(is_scope_w(tw) || is_const_w(tw) || is_short_type_w(tw) ||
              (tw.size() > 1 && g_ascii_isupper(tw[0])))) {
          break;
        }
        const gchar* ws = te;
        while (*ws == ' ' || *ws == '\t') ++ws;
        if (ws == te) break;
        scan = ws;
      }
      if (reached_decl && !chain.empty()) {
        // Verify declaration is followed by whitespace + identifier (or `(` for anonymous fn)
        const gchar* after = chain.back().e;
        const gchar* ws_after = after;
        while (*ws_after == ' ' || *ws_after == '\t') ++ws_after;
        bool valid_decl = (ws_after > after && (g_ascii_isalpha(*ws_after) || *ws_after == '_')) ||
                          (chain.back().w == "fn" && *ws_after == '(') ||
                          (chain.back().w == "function" && *ws_after == '(');
        if (valid_decl) {
          for (size_t idx = 0; idx < chain.size(); ++idx) {
            if (idx > 0) {
              for (const gchar* g = chain[idx - 1].e; g < chain[idx].s; ++g) {
                cur_col += (*g == '\t') ? 4 : 1;
              }
            }
            const auto& tk = chain[idx];
            int tlen = static_cast<int>(tk.e - tk.s);
            if (tk.w == "fn" || tk.w == "function" || tk.w == "class" || tk.w == "struct") {
              tab->block_lines[cur_line] = true;
            }
            if (is_scope_w(tk.w) || is_const_w(tk.w) || is_decl_w(tk.w)) {
              apply_span("keyword", tk.s, tk.e);
              push_seg(cur_line, cur_col, tlen, 1);
            } else {
              apply_span("type", tk.s, tk.e);
              push_seg(cur_line, cur_col, tlen, 4);
            }
            cur_col += tlen;
          }
          p = chain.back().e;
          line_first_word_seen = true;
          continue;
        }
      }
    }

    // Anahtar kelime / yerleşik / fonksiyon / tip
    if (g_ascii_isalpha(*p) || *p == '_') {
      const gchar* word_end = p + 1;
      while (g_ascii_isalnum(*word_end) || *word_end == '_') ++word_end;
      int len = static_cast<int>(word_end - p);
      std::string word(p, static_cast<size_t>(len));

      if (!line_first_word_seen && word_in_list(word, kBlockOpeners)) {
        tab->block_lines[cur_line] = true;
      }
      line_first_word_seen = true;

      if (word_in_list(word, kOlitinKeywords)) {
        apply_span("keyword", p, word_end);
        push_seg(cur_line, cur_col, len, 1);
      } else if (word_in_list(word, kOlitinBuiltins)) {
        apply_span("builtin", p, word_end);
        push_seg(cur_line, cur_col, len, 2);
      } else {
        const gchar* peek = word_end;
        while (*peek == ' ' || *peek == '\t') ++peek;
        if (*peek == '(') {
          apply_span("func", p, word_end);
          push_seg(cur_line, cur_col, len, 3);
        } else if (g_ascii_isupper(word[0])) {
          apply_span("type", p, word_end);
          push_seg(cur_line, cur_col, len, 4);
        } else {
          push_seg(cur_line, cur_col, len, 0);
        }
      }
      cur_col += len;
      p = word_end;
      continue;
    }

    // Sayılar
    if (g_ascii_isdigit(*p)) {
      const gchar* num_end = p + 1;
      if (*p == '0' && (*num_end == 'x' || *num_end == 'X')) {
        ++num_end;
        while (g_ascii_isxdigit(*num_end) || *num_end == '_') ++num_end;
      } else {
        while (g_ascii_isdigit(*num_end) || *num_end == '.' || *num_end == '_') {
          ++num_end;
        }
        if (*num_end == 'f' || *num_end == 'i') {
          while (g_ascii_isalnum(*num_end)) ++num_end;
        }
      }
      int len = static_cast<int>(num_end - p);
      apply_span("number", p, num_end);
      push_seg(cur_line, cur_col, len, 7);
      cur_col += len;
      p = num_end;
      line_first_word_seen = true;
      continue;
    }

    // Operatörler (-?-, =>, ??, ??=, ?., ?[, \/, .., += vb.)
    if ((*p == '-' && p[1] == '?' && p[2] == '-') ||
        (*p == '?' && (p[1] == '?' || p[1] == '.' || p[1] == '[')) ||
        (*p == '\\' && p[1] == '/') ||
        (*p == '.' && p[1] == '.') || is_operator_char(*p)) {
      const gchar* op_end = p + 1;
      if (*p == '-' && p[1] == '?' && p[2] == '-') {
        op_end = p + 3;
      } else if (*p == '?' && p[1] == '?' && p[2] == '=') {
        op_end = p + 3;
      } else if (*p == '\\' && p[1] == '/' && p[2] == '=') {
        op_end = p + 3;
      } else if ((*p == '.' && p[1] == '.') ||
                 (*p == '?' && (p[1] == '?' || p[1] == '.' || p[1] == '[')) ||
                 (*p == '\\' && p[1] == '/') ||
                 (*p == '=' && p[1] == '>') ||
                 (*op_end == '=' && (*p == '=' || *p == '~' || *p == '!' || *p == '<' || *p == '>' ||
                                     *p == '+' || *p == '-' || *p == '*' || *p == '/' || *p == '%')) ||
                 (*p == '-' && *op_end == '>')) {
        ++op_end;
      }
      int len = static_cast<int>(op_end - p);
      apply_span("op", p, op_end);
      push_seg(cur_line, cur_col, len, 8);
      cur_col += len;
      p = op_end;
      line_first_word_seen = true;
      continue;
    }

    if (*p == '(' || *p == ')' || *p == '{' || *p == '}' || *p == '[' ||
        *p == ']') {
      apply_span("bracket", p, p + 1);
      push_seg(cur_line, cur_col, 1, 0);
      ++cur_col;
      ++p;
      continue;
    }

    const gchar* next = g_utf8_next_char(p);
    ++cur_col;
    p = next;
  }

  g_free(text);
  if (state && state->minimap && state->minimap_visible) {
    gtk_widget_queue_draw(state->minimap);
  }
  if (state && state->line_gutter) {
    gtk_widget_queue_draw(state->line_gutter);
  }
}

static gboolean highlight_timeout_cb(gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  state->highlight_timer_id = 0;
  if (!state->shutting_down && state->active_tab) {
    rehighlight_tab(state, state->active_tab);
  }
  return G_SOURCE_REMOVE;
}

static void schedule_rehighlight(IdeState* state) {
  if (state->highlight_timer_id) {
    g_source_remove(state->highlight_timer_id);
    state->highlight_timer_id = 0;
  }
  if (!state->shutting_down && state->active_tab && state->active_tab->buffer) {
    gint char_cnt = gtk_text_buffer_get_char_count(state->active_tab->buffer);
    if (char_cnt < 80000) {
      rehighlight_tab(state, state->active_tab);
      return;
    }
  }
  state->highlight_timer_id = g_timeout_add(20, highlight_timeout_cb, state);
}

static void gutter_draw_func(GtkDrawingArea*, cairo_t* cr, int width,
                             int height, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  // Opak katmanlı kanal yüzeyi
  cairo_set_source_rgb(cr, 0.043, 0.059, 0.090);  // #0b0f17
  cairo_rectangle(cr, 0, 0, width, height);
  cairo_fill(cr);

  // Sağ kenar 1px ayırıcı
  cairo_set_source_rgb(cr, 0.106, 0.141, 0.208);  // #1b2435
  cairo_rectangle(cr, width - 1, 0, 1, height);
  cairo_fill(cr);

  if (!state->active_tab || !state->text_view) return;
  GtkTextView* tv = GTK_TEXT_VIEW(state->text_view);
  GtkTextBuffer* buffer = state->active_tab->buffer;

  PangoContext* tv_ctx = gtk_widget_get_pango_context(state->text_view);
  PangoLayout* layout = pango_cairo_create_layout(cr);
  const PangoFontDescription* ctx_desc =
      pango_context_get_font_description(tv_ctx);
  if (ctx_desc) {
    PangoFontDescription* desc = pango_font_description_copy(ctx_desc);
    pango_layout_set_font_description(layout, desc);
    pango_font_description_free(desc);
  }

  GdkRectangle visible;
  gtk_text_view_get_visible_rect(tv, &visible);

  GtkTextIter iter;
  gtk_text_view_get_line_at_y(tv, &iter, visible.y, nullptr);

  GtkTextIter cursor_iter;
  gtk_text_buffer_get_iter_at_mark(buffer, &cursor_iter,
                                   gtk_text_buffer_get_insert(buffer));
  int current_line = gtk_text_iter_get_line(&cursor_iter);

  while (true) {
    int buf_y = 0, line_h = 0;
    gtk_text_view_get_line_yrange(tv, &iter, &buf_y, &line_h);
    int gy = 0;
    gtk_text_view_buffer_to_window_coords(tv, GTK_TEXT_WINDOW_LEFT, 0, buf_y,
                                          nullptr, &gy);
    if (gy > height) break;

    int line_num = gtk_text_iter_get_line(&iter);
    if (gy + line_h >= 0) {
      bool is_curr = (line_num == current_line);
      if (is_curr) {
        cairo_set_source_rgb(cr, 0.086, 0.122, 0.188);  // #161f30
        cairo_rectangle(cr, 0, gy, width - 1, line_h);
        cairo_fill(cr);

        cairo_rounded_rect(cr, 2, gy + 2, 3, std::max(6, line_h - 4), 1.5);
        cairo_set_source_rgb(cr, 0.133, 0.827, 0.933);  // #22d3ee
        cairo_fill(cr);
      }

      // Hata / Uyarı veya Blok başlangıç göstergesi
      bool line_has_err = false;
      bool line_has_warn = false;
      for (const auto& dg : state->active_tab->diagnostics) {
        if (dg.line == line_num + 1) {
          if (dg.is_warning) line_has_warn = true;
          else line_has_err = true;
        }
      }
      if (line_has_err) {
        cairo_set_source_rgb(cr, 0.957, 0.247, 0.369);  // #f43f5e
        cairo_arc(cr, 9, gy + line_h * 0.5, 3.2, 0, 2.0 * G_PI);
        cairo_fill(cr);
      } else if (line_has_warn) {
        cairo_set_source_rgb(cr, 0.984, 0.749, 0.141);  // #fbbf24
        cairo_arc(cr, 9, gy + line_h * 0.5, 3.0, 0, 2.0 * G_PI);
        cairo_fill(cr);
      }
      if (line_num < static_cast<int>(state->active_tab->block_lines.size()) &&
          state->active_tab->block_lines[line_num]) {
        cairo_set_source_rgb(cr, is_curr ? 0.133 : 0.255,
                             is_curr ? 0.827 : 0.345,
                             is_curr ? 0.933 : 0.475);
        cairo_arc(cr, width - 7, gy + line_h * 0.5, 1.9, 0, 2.0 * G_PI);
        cairo_fill(cr);
      }

      char num_text[32];
      g_snprintf(num_text, sizeof(num_text), "%d", line_num + 1);
      pango_layout_set_text(layout, num_text, -1);
      int tw = 0, th = 0;
      pango_layout_get_pixel_size(layout, &tw, &th);

      if (is_curr) {
        cairo_set_source_rgb(cr, 0.133, 0.827, 0.933);  // #22d3ee
      } else {
        cairo_set_source_rgb(cr, 0.333, 0.404, 0.514);  // #556783
      }
      cairo_move_to(cr, width - tw - 14, gy + (line_h - th) * 0.5);
      pango_cairo_show_layout(cr, layout);
    }

    if (!gtk_text_iter_forward_line(&iter)) break;
  }

  g_object_unref(layout);
}

static void minimap_draw_func(GtkDrawingArea*, cairo_t* cr, int width,
                              int height, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);

  // Opak minimap arkaplanı
  cairo_set_source_rgb(cr, 0.043, 0.059, 0.090);  // #0b0f17
  cairo_rectangle(cr, 0, 0, width, height);
  cairo_fill(cr);

  // Sol 1px çizgi
  cairo_set_source_rgb(cr, 0.106, 0.141, 0.208);  // #1b2435
  cairo_rectangle(cr, 0, 0, 1, height);
  cairo_fill(cr);

  if (!state->active_tab || !state->text_view) return;
  const auto& lines = state->active_tab->minimap_lines;
  int total_lines = std::max(1, static_cast<int>(lines.size()));

  const double line_pitch = 3.6;
  const double bar_h = 2.0;
  const double max_content_h = total_lines * line_pitch + 16.0;
  double scale = 1.0;
  if (max_content_h > height && height > 20) {
    scale = (height - 16.0) / (total_lines * line_pitch);
  }
  double pitch = std::max(1.2, line_pitch * scale);
  double draw_bar_h = std::max(1.0, std::min(bar_h, pitch * 0.72));

  // Görünür pencere (viewport lens)
  GtkAdjustment* vadj =
      gtk_scrollable_get_vadjustment(GTK_SCROLLABLE(state->text_view));
  if (vadj) {
    double upper = std::max(1.0, gtk_adjustment_get_upper(vadj));
    double page = gtk_adjustment_get_page_size(vadj);
    double val = gtk_adjustment_get_value(vadj);
    double drawn_span = total_lines * pitch;
    double vy = 8.0 + (val / upper) * drawn_span;
    double vh = std::max(18.0, (page / upper) * drawn_span);
    if (vy + vh > height - 2) vh = std::max(14.0, height - 2 - vy);

    cairo_rounded_rect(cr, 3, vy, width - 6, vh, 4);
    cairo_set_source_rgb(cr, 0.086, 0.125, 0.192);  // opak vurgulu lens
    cairo_fill_preserve(cr);
    cairo_set_source_rgb(cr, 0.133, 0.494, 0.620);  // cyan kenar
    cairo_set_line_width(cr, 1.0);
    cairo_stroke(cr);
  }

  // Satır bloklarını çiz
  for (int i = 0; i < total_lines; ++i) {
    double y = 8.0 + i * pitch;
    if (y > height - 4) break;
    for (const MinimapSeg& seg : lines[i]) {
      double x = 7.0 + seg.start_col * 1.15;
      double w = std::max(2.0, seg.len * 1.15);
      if (x >= width - 6) continue;
      if (x + w > width - 6) w = (width - 6) - x;

      switch (seg.kind) {
        case 1: cairo_set_source_rgb(cr, 0.780, 0.573, 0.918); break;  // keyword
        case 2: cairo_set_source_rgb(cr, 0.133, 0.827, 0.933); break;  // builtin
        case 3: cairo_set_source_rgb(cr, 0.376, 0.647, 0.980); break;  // func
        case 4: cairo_set_source_rgb(cr, 0.984, 0.749, 0.141); break;  // type
        case 5: cairo_set_source_rgb(cr, 0.290, 0.871, 0.502); break;  // string
        case 6: cairo_set_source_rgb(cr, 0.320, 0.380, 0.470); break;  // comment
        case 7: cairo_set_source_rgb(cr, 0.984, 0.573, 0.235); break;  // number
        case 8: cairo_set_source_rgb(cr, 0.957, 0.447, 0.714); break;  // op
        default: cairo_set_source_rgb(cr, 0.420, 0.500, 0.620); break; // plain
      }
      cairo_rectangle(cr, x, y, w, draw_bar_h);
      cairo_fill(cr);
    }
  }

  // İmlecin bulunduğu satır çizgisi
  GtkTextIter cursor_iter;
  gtk_text_buffer_get_iter_at_mark(
      state->active_tab->buffer, &cursor_iter,
      gtk_text_buffer_get_insert(state->active_tab->buffer));
  int cur_line = gtk_text_iter_get_line(&cursor_iter);
  double cy = 8.0 + cur_line * pitch;
  if (cy < height - 2) {
    cairo_set_source_rgb(cr, 0.133, 0.827, 0.933);
    cairo_rectangle(cr, 1, cy - 0.5, 4, std::max(2.0, draw_bar_h + 1.0));
    cairo_fill(cr);
  }
}

static void minimap_scroll_to_y(IdeState* state, double y) {
  if (!state->active_tab || !state->minimap || !state->text_view) return;
  GtkAdjustment* vadj =
      gtk_scrollable_get_vadjustment(GTK_SCROLLABLE(state->text_view));
  if (!vadj) return;

  double upper = gtk_adjustment_get_upper(vadj);
  double page = gtk_adjustment_get_page_size(vadj);
  if (upper <= page) return;

  int total_lines =
      std::max(1, static_cast<int>(state->active_tab->minimap_lines.size()));
  int widget_h = std::max(20, gtk_widget_get_height(state->minimap));
  const double line_pitch = 3.6;
  double scale = (total_lines * line_pitch + 16.0 > widget_h)
                     ? (widget_h - 16.0) / (total_lines * line_pitch)
                     : 1.0;
  double drawn_span = std::max(16.0, total_lines * std::max(1.2, line_pitch * scale));

  double ratio = std::clamp((y - 8.0) / drawn_span, 0.0, 1.0);
  double target = std::clamp(ratio * upper - page * 0.5, 0.0, upper - page);
  gtk_adjustment_set_value(vadj, target);
}

static void on_minimap_pressed(GtkGestureClick*, int, double, double y,
                               gpointer data) {
  minimap_scroll_to_y(static_cast<IdeState*>(data), y);
}

static void on_minimap_drag_begin(GtkGestureDrag*, double, double start_y,
                                  gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  state->minimap_drag_start_y = start_y;
  minimap_scroll_to_y(state, start_y);
}

static void on_minimap_drag_update(GtkGestureDrag*, double, double offset_y,
                                   gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  minimap_scroll_to_y(state, state->minimap_drag_start_y + offset_y);
}

static void on_vscroll_changed(GtkAdjustment*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (state->line_gutter) gtk_widget_queue_draw(state->line_gutter);
  if (state->minimap && state->minimap_visible) {
    gtk_widget_queue_draw(state->minimap);
  }
}

// ---------------------------------------------------------------------------
// Sekme Yönetimi
// ---------------------------------------------------------------------------

static void update_tab_visuals(IdeState* state, EditorTab* tab) {
  if (!tab) return;
  gtk_label_set_text(GTK_LABEL(tab->title_label),
                     tab->display_name ? tab->display_name : "untitled.oli");
  gtk_widget_set_visible(tab->dirty_dot, tab->dirty ? TRUE : FALSE);
  if (tab == state->active_tab) {
    gtk_widget_add_css_class(tab->tab_box, "active-tab");
    update_breadcrumbs(state);
  } else {
    gtk_widget_remove_css_class(tab->tab_box, "active-tab");
  }
}

static void refresh_all_tabs(IdeState* state) {
  for (EditorTab* tab : state->tabs) update_tab_visuals(state, tab);
}

static void on_find_query_changed(GtkWidget*, gpointer data);

static void schedule_diagnostics(IdeState* state, bool immediate = false);

static void switch_to_tab(IdeState* state, EditorTab* tab) {
  if (!tab || state->shutting_down) return;
  state->switching_tab = true;
  state->active_tab = tab;
  gtk_text_view_set_buffer(GTK_TEXT_VIEW(state->text_view), tab->buffer);
  state->switching_tab = false;

  refresh_all_tabs(state);
  rehighlight_tab(state, tab);
  update_cursor_ui(state);
  schedule_diagnostics(state, true);

  if (gtk_widget_get_visible(state->find_bar)) {
    on_find_query_changed(state->find_entry, state);
  }

  std::string msg = "Olitin • ";
  msg += tab->display_name ? tab->display_name : "untitled.oli";
  if (tab->dirty) msg += " (kaydedilmedi)";
  set_status(state, msg.c_str(), "dot-idle");
  gtk_widget_grab_focus(state->text_view);
}

static EditorTab* find_tab_by_path(IdeState* state, const char* path) {
  if (!path) return nullptr;
  for (EditorTab* tab : state->tabs) {
    if (tab->file_path && g_str_equal(tab->file_path, path)) return tab;
  }
  return nullptr;
}

static void update_autocomplete(IdeState* state, bool force_open = false);

static void on_buffer_changed(GtkTextBuffer* buffer, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (state->shutting_down || state->switching_tab) return;
  for (EditorTab* tab : state->tabs) {
    if (tab->buffer == buffer) {
      bool now_dirty = (buffer_text(buffer) != tab->saved_content);
      if (now_dirty != tab->dirty) {
        tab->dirty = now_dirty;
        update_tab_visuals(state, tab);
      }
      break;
    }
  }
  if (state->active_tab && state->active_tab->buffer == buffer) {
    schedule_rehighlight(state);
    update_cursor_ui(state);
    schedule_diagnostics(state, false);
    if (!state->ac_inserting) {
      update_autocomplete(state, false);
    }
  }
}

static void on_cursor_moved(GObject* object, GParamSpec*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (state->shutting_down || state->switching_tab) return;
  if (state->active_tab && GTK_TEXT_BUFFER(object) == state->active_tab->buffer) {
    update_cursor_ui(state);
  }
}

static EditorTab* create_tab(IdeState* state, const char* file_path,
                             const char* title, const char* content,
                             bool mark_dirty);

static void close_tab(IdeState* state, EditorTab* tab) {
  if (!tab || state->shutting_down) return;
  auto it = std::find(state->tabs.begin(), state->tabs.end(), tab);
  if (it == state->tabs.end()) return;
  size_t idx = static_cast<size_t>(it - state->tabs.begin());

  gtk_box_remove(GTK_BOX(state->tab_strip), tab->tab_box);
  state->tabs.erase(it);

  bool was_active = (state->active_tab == tab);
  g_free(tab->file_path);
  g_free(tab->display_name);
  g_clear_object(&tab->buffer);
  delete tab;

  if (state->tabs.empty()) {
    char name[64];
    g_snprintf(name, sizeof(name), "yeni_%d.oli", state->untitled_counter++);
    EditorTab* fresh =
        create_tab(state, nullptr, name, "print(\"Merhaba Olitin!\")\n", false);
    switch_to_tab(state, fresh);
  } else if (was_active) {
    size_t next_idx = idx < state->tabs.size() ? idx : state->tabs.size() - 1;
    switch_to_tab(state, state->tabs[next_idx]);
  }
}

static void on_tab_clicked(GtkButton*, gpointer data) {
  EditorTab* tab = static_cast<EditorTab*>(data);
  IdeState* state = static_cast<IdeState*>(
      g_object_get_data(G_OBJECT(tab->tab_button), "ide_state"));
  if (state) switch_to_tab(state, tab);
}

static void request_close_tab(IdeState* state, EditorTab* tab);

static void on_tab_close_clicked(GtkButton*, gpointer data) {
  EditorTab* tab = static_cast<EditorTab*>(data);
  IdeState* state = static_cast<IdeState*>(
      g_object_get_data(G_OBJECT(tab->close_button), "ide_state"));
  if (state) request_close_tab(state, tab);
}

static EditorTab* create_tab(IdeState* state, const char* file_path,
                             const char* title, const char* content,
                             bool mark_dirty) {
  EditorTab* tab = new EditorTab();
  tab->file_path = file_path ? g_strdup(file_path) : nullptr;
  tab->display_name = g_strdup(title ? title : "yeni.oli");
  tab->dirty = mark_dirty;
  tab->saved_content = mark_dirty ? std::string() : std::string(content ? content : "");

  tab->buffer = gtk_text_buffer_new(nullptr);
  gtk_text_buffer_set_enable_undo(tab->buffer, TRUE);
  setup_syntax_tags(tab->buffer, state->theme);

  bool prev_switch = state->switching_tab;
  state->switching_tab = true;
  gtk_text_buffer_set_text(tab->buffer, content ? content : "", -1);
  state->switching_tab = prev_switch;

  g_signal_connect(tab->buffer, "changed", G_CALLBACK(on_buffer_changed), state);
  g_signal_connect(tab->buffer, "notify::cursor-position",
                   G_CALLBACK(on_cursor_moved), state);

  tab->tab_box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 2);
  gtk_widget_add_css_class(tab->tab_box, "editor-tab");

  tab->tab_button = gtk_button_new();
  gtk_widget_add_css_class(tab->tab_button, "tab-btn");
  GtkWidget* inner = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  GtkWidget* ficon = nullptr;
  if (g_str_has_suffix(tab->display_name, ".oli") ||
      g_str_has_suffix(tab->display_name, ".olitin")) {
    ficon = make_olitin_icon_widget(15);
  } else {
    ficon = gtk_image_new_from_icon_name("text-x-generic-symbolic");
    gtk_image_set_pixel_size(GTK_IMAGE(ficon), 14);
  }
  gtk_widget_add_css_class(ficon, "tab-icon");
  tab->title_label = gtk_label_new(tab->display_name);
  gtk_label_set_max_width_chars(GTK_LABEL(tab->title_label), 24);
  gtk_label_set_ellipsize(GTK_LABEL(tab->title_label), PANGO_ELLIPSIZE_MIDDLE);
  tab->dirty_dot = gtk_label_new("●");
  gtk_widget_add_css_class(tab->dirty_dot, "dirty-dot");
  gtk_widget_set_visible(tab->dirty_dot, tab->dirty ? TRUE : FALSE);

  gtk_box_append(GTK_BOX(inner), ficon);
  gtk_box_append(GTK_BOX(inner), tab->title_label);
  gtk_box_append(GTK_BOX(inner), tab->dirty_dot);
  gtk_button_set_child(GTK_BUTTON(tab->tab_button), inner);

  g_object_set_data(G_OBJECT(tab->tab_button), "ide_state", state);
  g_signal_connect(tab->tab_button, "clicked", G_CALLBACK(on_tab_clicked), tab);

  tab->close_button = gtk_button_new_from_icon_name("window-close-symbolic");
  gtk_widget_add_css_class(tab->close_button, "tab-close");
  gtk_widget_set_tooltip_text(tab->close_button, "Sekmeyi kapat (Ctrl+K / Ctrl+W)");
  g_object_set_data(G_OBJECT(tab->close_button), "ide_state", state);
  g_signal_connect(tab->close_button, "clicked",
                   G_CALLBACK(on_tab_close_clicked), tab);

  gtk_box_append(GTK_BOX(tab->tab_box), tab->tab_button);
  gtk_box_append(GTK_BOX(tab->tab_box), tab->close_button);
  gtk_box_append(GTK_BOX(state->tab_strip), tab->tab_box);

  state->tabs.push_back(tab);
  return tab;
}

// ---------------------------------------------------------------------------
// Dosya Gezgini & Proje İşlemleri
// ---------------------------------------------------------------------------

static void refresh_file_list(IdeState* state);

static void open_file(IdeState* state, const char* path) {
  if (!path) return;
  if (EditorTab* existing = find_tab_by_path(state, path)) {
    switch_to_tab(state, existing);
    return;
  }

  gchar* contents = nullptr;
  gsize length = 0;
  GError* error = nullptr;
  if (!g_file_get_contents(path, &contents, &length, &error)) {
    set_output(state,
               std::string("Dosya açılamadı:\n") +
                   (error ? error->message : "Bilinmeyen hata") + "\n",
               "stderr");
    set_status(state, "Dosya açılamadı", "dot-err");
    g_clear_error(&error);
    return;
  }

  gchar* valid_content =
      g_utf8_make_valid(contents ? contents : "", static_cast<gssize>(length));
  g_free(contents);

  char* basename = g_path_get_basename(path);
  EditorTab* tab = create_tab(state, path, basename, valid_content, false);
  g_free(basename);
  g_free(valid_content);

  switch_to_tab(state, tab);
}

static bool save_tab(IdeState* state, EditorTab* tab, const char* path) {
  if (!tab || !path) return false;
  std::string text = buffer_text(tab->buffer);
  GError* error = nullptr;
  if (!g_file_set_contents(path, text.c_str(), static_cast<gssize>(text.size()),
                           &error)) {
    set_output(state,
               std::string("Dosya kaydedilemedi:\n") +
                   (error ? error->message : "Bilinmeyen hata") + "\n",
               "stderr");
    set_status(state, "Kaydetme hatası", "dot-err");
    g_clear_error(&error);
    return false;
  }

  char* saved_path = g_strdup(path);
  g_free(tab->file_path);
  tab->file_path = saved_path;
  g_free(tab->display_name);
  tab->display_name = g_path_get_basename(path);
  tab->saved_content = text;
  tab->dirty = false;
  update_tab_visuals(state, tab);
  if (state->project_folder) refresh_file_list(state);

  std::string msg = "Kaydedildi • ";
  msg += tab->display_name;
  set_status(state, msg.c_str(), "dot-ok");
  return true;
}


// ---------------------------------------------------------------------------
// Modern Koyu Temalı Modal Diyaloglar (Tüm GTK 4 Sürümleriyle Uyumlu)
// ---------------------------------------------------------------------------

static void show_save_dialog(IdeState* state, EditorTab* tab,
                             bool run_after = false, bool close_after = false);

static void show_input_dialog(IdeState* state, const char* title,
                              const char* subtitle, const char* placeholder,
                              const char* initial_text, const char* ok_label,
                              std::function<void(const std::string&)> on_ok) {
  state->modal_open = true;
  GtkWidget* dlg = gtk_window_new();
  gtk_window_set_title(GTK_WINDOW(dlg), title);
  gtk_window_set_transient_for(GTK_WINDOW(dlg), GTK_WINDOW(state->window));
  gtk_window_set_modal(GTK_WINDOW(dlg), TRUE);
  gtk_window_set_resizable(GTK_WINDOW(dlg), FALSE);
  gtk_window_set_default_size(GTK_WINDOW(dlg), 420, -1);
  gtk_widget_add_css_class(dlg, "studio-dialog");

  GtkWidget* box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 10);
  gtk_widget_set_margin_top(box, 16);
  gtk_widget_set_margin_bottom(box, 16);
  gtk_widget_set_margin_start(box, 16);
  gtk_widget_set_margin_end(box, 16);

  GtkWidget* lbl = gtk_label_new(subtitle);
  gtk_widget_add_css_class(lbl, "dialog-sub");
  gtk_widget_set_halign(lbl, GTK_ALIGN_START);
  gtk_label_set_wrap(GTK_LABEL(lbl), TRUE);

  GtkWidget* entry = gtk_entry_new();
  if (placeholder) gtk_entry_set_placeholder_text(GTK_ENTRY(entry), placeholder);
  if (initial_text) gtk_editable_set_text(GTK_EDITABLE(entry), initial_text);

  GtkWidget* btns = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  gtk_widget_set_halign(btns, GTK_ALIGN_END);
  gtk_widget_set_margin_top(btns, 6);
  GtkWidget* cancel_btn = gtk_button_new_with_label("İptal");
  GtkWidget* ok_btn = gtk_button_new_with_label(ok_label ? ok_label : "Tamam");
  gtk_widget_add_css_class(ok_btn, "run-btn");
  gtk_box_append(GTK_BOX(btns), cancel_btn);
  gtk_box_append(GTK_BOX(btns), ok_btn);

  gtk_box_append(GTK_BOX(box), lbl);
  gtk_box_append(GTK_BOX(box), entry);
  gtk_box_append(GTK_BOX(box), btns);
  gtk_window_set_child(GTK_WINDOW(dlg), box);

  struct InputCtx {
    IdeState* state;
    GtkWidget* dlg;
    GtkWidget* entry;
    std::function<void(const std::string&)> cb;
  };
  InputCtx* ctx = new InputCtx{state, dlg, entry, std::move(on_ok)};
  g_object_set_data_full(G_OBJECT(dlg), "input_ctx", ctx,
                         [](gpointer p) { delete static_cast<InputCtx*>(p); });

  auto confirm_fn = +[](GtkWidget*, gpointer data) {
    InputCtx* c = static_cast<InputCtx*>(data);
    std::string val = trim_copy(gtk_editable_get_text(GTK_EDITABLE(c->entry)));
    auto fn = c->cb;
    GtkWidget* w = c->dlg;
    c->state->modal_open = false;
    gtk_window_destroy(GTK_WINDOW(w));
    if (!val.empty() && fn) fn(val);
  };
  g_signal_connect(ok_btn, "clicked", G_CALLBACK(confirm_fn), ctx);
  g_signal_connect(entry, "activate", G_CALLBACK(confirm_fn), ctx);
  g_signal_connect(cancel_btn, "clicked",
                   G_CALLBACK(+[](GtkWidget*, gpointer data) {
                     InputCtx* c = static_cast<InputCtx*>(data);
                     c->state->modal_open = false;
                     gtk_window_destroy(GTK_WINDOW(c->dlg));
                   }),
                   ctx);
  g_signal_connect(dlg, "close-request",
                   G_CALLBACK(+[](GtkWindow*, gpointer data) -> gboolean {
                     InputCtx* c = static_cast<InputCtx*>(data);
                     c->state->modal_open = false;
                     return FALSE;
                   }),
                   ctx);

  GtkEventController* kctrl = gtk_event_controller_key_new();
  g_signal_connect(kctrl, "key-pressed",
                   G_CALLBACK(+[](GtkEventControllerKey*, guint kv, guint,
                                  GdkModifierType, gpointer data) -> gboolean {
                     if (kv == GDK_KEY_Escape) {
                       InputCtx* c = static_cast<InputCtx*>(data);
                       c->state->modal_open = false;
                       gtk_window_destroy(GTK_WINDOW(c->dlg));
                       return TRUE;
                     }
                     return FALSE;
                   }),
                   ctx);
  gtk_widget_add_controller(dlg, kctrl);

  gtk_window_present(GTK_WINDOW(dlg));
  gtk_widget_grab_focus(entry);
  if (initial_text && *initial_text) {
    std::string init_s(initial_text);
    size_t dot = init_s.rfind('.');
    int sel_end = (dot != std::string::npos && dot > 0) ? static_cast<int>(dot) : -1;
    gtk_editable_select_region(GTK_EDITABLE(entry), 0, sel_end);
  }
}

static void show_three_way_dialog(IdeState* state, const char* title,
                                  const char* message, const char* yes_label,
                                  const char* no_label,
                                  std::function<void()> on_yes,
                                  std::function<void()> on_no) {
  state->modal_open = true;
  GtkWidget* dlg = gtk_window_new();
  gtk_window_set_title(GTK_WINDOW(dlg), title);
  gtk_window_set_transient_for(GTK_WINDOW(dlg), GTK_WINDOW(state->window));
  gtk_window_set_modal(GTK_WINDOW(dlg), TRUE);
  gtk_window_set_resizable(GTK_WINDOW(dlg), FALSE);
  gtk_window_set_default_size(GTK_WINDOW(dlg), 430, -1);
  gtk_widget_add_css_class(dlg, "studio-dialog");

  GtkWidget* box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 12);
  gtk_widget_set_margin_top(box, 16);
  gtk_widget_set_margin_bottom(box, 16);
  gtk_widget_set_margin_start(box, 16);
  gtk_widget_set_margin_end(box, 16);

  GtkWidget* lbl = gtk_label_new(message);
  gtk_widget_add_css_class(lbl, "dialog-sub");
  gtk_widget_set_halign(lbl, GTK_ALIGN_START);
  gtk_label_set_wrap(GTK_LABEL(lbl), TRUE);

  GtkWidget* btns = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  gtk_widget_set_halign(btns, GTK_ALIGN_END);
  GtkWidget* cancel_btn = gtk_button_new_with_label("İptal");
  GtkWidget* no_btn = no_label ? gtk_button_new_with_label(no_label) : nullptr;
  GtkWidget* yes_btn = gtk_button_new_with_label(yes_label ? yes_label : "Evet");
  gtk_widget_add_css_class(yes_btn, "run-btn");
  if (no_btn) gtk_widget_add_css_class(no_btn, "stop-btn");

  gtk_box_append(GTK_BOX(btns), cancel_btn);
  if (no_btn) gtk_box_append(GTK_BOX(btns), no_btn);
  gtk_box_append(GTK_BOX(btns), yes_btn);

  gtk_box_append(GTK_BOX(box), lbl);
  gtk_box_append(GTK_BOX(box), btns);
  gtk_window_set_child(GTK_WINDOW(dlg), box);

  struct ThreeCtx {
    IdeState* state;
    GtkWidget* dlg;
    std::function<void()> on_yes;
    std::function<void()> on_no;
  };
  ThreeCtx* ctx = new ThreeCtx{state, dlg, std::move(on_yes), std::move(on_no)};
  g_object_set_data_full(G_OBJECT(dlg), "three_ctx", ctx,
                         [](gpointer p) { delete static_cast<ThreeCtx*>(p); });

  g_signal_connect(yes_btn, "clicked",
                   G_CALLBACK(+[](GtkWidget*, gpointer data) {
                     ThreeCtx* c = static_cast<ThreeCtx*>(data);
                     auto fn = c->on_yes;
                     GtkWidget* w = c->dlg;
                     c->state->modal_open = false;
                     gtk_window_destroy(GTK_WINDOW(w));
                     if (fn) fn();
                   }),
                   ctx);
  if (no_btn) {
    g_signal_connect(no_btn, "clicked",
                     G_CALLBACK(+[](GtkWidget*, gpointer data) {
                       ThreeCtx* c = static_cast<ThreeCtx*>(data);
                       auto fn = c->on_no;
                       GtkWidget* w = c->dlg;
                       c->state->modal_open = false;
                       gtk_window_destroy(GTK_WINDOW(w));
                       if (fn) fn();
                     }),
                     ctx);
  }
  g_signal_connect(cancel_btn, "clicked",
                   G_CALLBACK(+[](GtkWidget*, gpointer data) {
                     ThreeCtx* c = static_cast<ThreeCtx*>(data);
                     c->state->modal_open = false;
                     gtk_window_destroy(GTK_WINDOW(c->dlg));
                   }),
                   ctx);
  g_signal_connect(dlg, "close-request",
                   G_CALLBACK(+[](GtkWindow*, gpointer data) -> gboolean {
                     ThreeCtx* c = static_cast<ThreeCtx*>(data);
                     c->state->modal_open = false;
                     return FALSE;
                   }),
                   ctx);

  GtkEventController* kctrl = gtk_event_controller_key_new();
  g_signal_connect(kctrl, "key-pressed",
                   G_CALLBACK(+[](GtkEventControllerKey*, guint kv, guint,
                                  GdkModifierType, gpointer data) -> gboolean {
                     if (kv == GDK_KEY_Escape) {
                       ThreeCtx* c = static_cast<ThreeCtx*>(data);
                       c->state->modal_open = false;
                       gtk_window_destroy(GTK_WINDOW(c->dlg));
                       return TRUE;
                     }
                     return FALSE;
                   }),
                   ctx);
  gtk_widget_add_controller(dlg, kctrl);

  gtk_window_present(GTK_WINDOW(dlg));
  gtk_widget_grab_focus(yes_btn);
}

static void request_close_tab(IdeState* state, EditorTab* tab) {
  if (!tab || state->shutting_down) return;
  if (!tab->dirty) {
    close_tab(state, tab);
    return;
  }
  std::string msg = "'";
  msg += tab->display_name ? tab->display_name : "yeni.oli";
  msg += "' dosyasında kaydedilmemiş değişiklikler var.\nKapatmadan önce kaydedilsin mi?";
  show_three_way_dialog(
      state, "Kaydedilsin mi?", msg.c_str(), "Kaydet", "Kaydetme",
      [state, tab]() {
        if (tab->file_path) {
          if (save_tab(state, tab, tab->file_path)) {
            close_tab(state, tab);
          }
        } else {
          show_save_dialog(state, tab, false, true);
        }
      },
      [state, tab]() { close_tab(state, tab); });
}

static void close_all_tabs_clean(IdeState* state) {
  if (!state || state->shutting_down) return;
  state->switching_tab = true;
  for (EditorTab* tab : state->tabs) {
    if (tab->tab_box && gtk_widget_get_parent(tab->tab_box) == state->tab_strip) {
      gtk_box_remove(GTK_BOX(state->tab_strip), tab->tab_box);
    }
    g_free(tab->file_path);
    g_free(tab->display_name);
    g_clear_object(&tab->buffer);
    delete tab;
  }
  state->tabs.clear();
  state->active_tab = nullptr;
  state->untitled_counter = 1;
  state->switching_tab = false;

  char name[64];
  g_snprintf(name, sizeof(name), "yeni_%d.oli", state->untitled_counter++);
  EditorTab* fresh =
      create_tab(state, nullptr, name, "print(\"Merhaba Olitin!\")\n", false);
  switch_to_tab(state, fresh);
}

static void do_close_folder_now(IdeState* state) {
  if (!state) return;
  close_all_tabs_clean(state);
  g_free(state->project_folder);
  state->project_folder = nullptr;
  state->expanded_dirs.clear();
  state->selected_explorer_path.clear();
  state->selected_explorer_is_dir = false;
  refresh_file_list(state);
  update_breadcrumbs(state);
  save_session_to_disk(state);
  set_status(state, tr(state, "Klasör kapatıldı", "Folder closed"), "dot-idle");
}

static void do_open_folder_now(IdeState* state, const std::string& folder_path) {
  if (!state || folder_path.empty()) return;
  bool switching_workspace =
      (state->project_folder == nullptr ||
       !g_str_equal(state->project_folder, folder_path.c_str()));
  if (switching_workspace) {
    close_all_tabs_clean(state);
    state->expanded_dirs.clear();
    state->selected_explorer_path.clear();
    state->selected_explorer_is_dir = false;
  }
  g_free(state->project_folder);
  state->project_folder = g_strdup(folder_path.c_str());
  char* base = g_path_get_basename(folder_path.c_str());
  std::string msg = tr(state, "Proje • ", "Project • ");
  msg += base ? base : folder_path;
  set_status(state, msg.c_str(), "dot-idle");
  g_free(base);
  refresh_file_list(state);
  update_breadcrumbs(state);
  save_session_to_disk(state);
}

static void request_open_folder_path(IdeState* state, const std::string& folder_path) {
  if (!state || folder_path.empty()) return;
  if (state->project_folder && g_str_equal(state->project_folder, folder_path.c_str())) {
    refresh_file_list(state);
    return;
  }
  std::vector<EditorTab*> dirty_tabs;
  for (EditorTab* t : state->tabs) {
    if (t->dirty) dirty_tabs.push_back(t);
  }
  if (dirty_tabs.empty()) {
    do_open_folder_now(state, folder_path);
    return;
  }
  std::string msg = std::to_string(dirty_tabs.size()) +
                    tr(state,
                       " açık dosyada kaydedilmemiş değişiklik var.\nYeni klasörü açmadan önce tümü kaydedilsin mi?",
                       " open file(s) have unsaved changes.\nSave all before switching folders?");
  show_three_way_dialog(
      state,
      tr(state, "Klasör Değiştir — Kaydedilsin mi?", "Switch Folder — Save Changes?"),
      msg.c_str(),
      tr(state, "Tümünü Kaydet", "Save All"),
      tr(state, "Kaydetme", "Don't Save"),
      [state, folder_path]() {
        bool all_saved = true;
        for (EditorTab* t : state->tabs) {
          if (!t->dirty) continue;
          if (t->file_path) {
            if (!save_tab(state, t, t->file_path)) all_saved = false;
          } else {
            switch_to_tab(state, t);
            show_save_dialog(state, t, false, false);
            all_saved = false;
            break;
          }
        }
        if (all_saved) do_open_folder_now(state, folder_path);
      },
      [state, folder_path]() { do_open_folder_now(state, folder_path); });
}

static void request_close_folder(IdeState* state) {
  if (!state->project_folder) {
    set_status(state, "Açık bir proje klasörü yok", "dot-warn");
    return;
  }
  std::vector<EditorTab*> dirty_tabs;
  for (EditorTab* t : state->tabs) {
    if (t->dirty) dirty_tabs.push_back(t);
  }
  if (dirty_tabs.empty()) {
    do_close_folder_now(state);
    return;
  }
  std::string msg = std::to_string(dirty_tabs.size()) +
                    " açık dosyada kaydedilmemiş değişiklik var.\nKlasörü kapatmadan önce tümü kaydedilsin mi?";
  show_three_way_dialog(
      state, "Klasörü Kapat — Kaydedilsin mi?", msg.c_str(),
      "Tümünü Kaydet", "Kaydetme",
      [state]() {
        bool all_saved = true;
        for (EditorTab* t : state->tabs) {
          if (!t->dirty) continue;
          if (t->file_path) {
            if (!save_tab(state, t, t->file_path)) all_saved = false;
          } else {
            switch_to_tab(state, t);
            show_save_dialog(state, t, false, false);
            all_saved = false;
            break;
          }
        }
        if (all_saved) do_close_folder_now(state);
      },
      [state]() { do_close_folder_now(state); });
}

// ---------------------------------------------------------------------------
// Renk Paleti & Tema Düzenleyici (Ctrl + P)
// ---------------------------------------------------------------------------

static std::vector<ThemeColors> get_preset_themes() {
  ThemeColors obsidian;

  ThemeColors neon;
  neon.name = "Midnight Neon";
  neon.editor_bg = "#090d16";
  neon.editor_fg = "#f1f5f9";
  neon.current_line = "#131c2e";
  neon.accent = "#38bdf8";
  neon.keyword = "#f472b6";
  neon.builtin = "#2dd4bf";
  neon.func = "#38bdf8";
  neon.type = "#facc15";
  neon.str = "#86efac";
  neon.comment = "#64748b";
  neon.number = "#fb923c";
  neon.op = "#e879f9";
  neon.tag = "#fde047";

  ThemeColors emerald;
  emerald.name = "Olitin Olive";
  emerald.editor_bg = "#0b1411";
  emerald.editor_fg = "#e2f1ea";
  emerald.current_line = "#13241e";
  emerald.accent = "#34d399";
  emerald.keyword = "#a3e635";
  emerald.builtin = "#34d399";
  emerald.func = "#60a5fa";
  emerald.type = "#fbbf24";
  emerald.str = "#fde68a";
  emerald.comment = "#5b7a6d";
  emerald.number = "#fb923c";
  emerald.op = "#2dd4bf";
  emerald.tag = "#facc15";

  ThemeColors monokai;
  monokai.name = "Monokai Pro";
  monokai.editor_bg = "#1e1f1c";
  monokai.editor_fg = "#f8f8f2";
  monokai.current_line = "#2c2e28";
  monokai.accent = "#a6e22e";
  monokai.keyword = "#f92672";
  monokai.builtin = "#66d9ef";
  monokai.func = "#a6e22e";
  monokai.type = "#fd971f";
  monokai.str = "#e6db74";
  monokai.comment = "#75715e";
  monokai.number = "#ae81ff";
  monokai.op = "#f92672";
  monokai.tag = "#66d9ef";

  ThemeColors crimson;
  crimson.name = "Crimson Dark";
  crimson.editor_bg = "#140b10";
  crimson.editor_fg = "#f8e9ef";
  crimson.current_line = "#24131c";
  crimson.accent = "#fb7185";
  crimson.keyword = "#fb7185";
  crimson.builtin = "#38bdf8";
  crimson.func = "#c084fc";
  crimson.type = "#fbbf24";
  crimson.str = "#4ade80";
  crimson.comment = "#7a5b69";
  crimson.number = "#fdba74";
  crimson.op = "#f43f5e";
  crimson.tag = "#facc15";

  return {obsidian, neon, emerald, monokai, crimson};
}

static void show_theme_palette_dialog(IdeState* state) {
  if (state->palette_window) {
    gtk_window_present(GTK_WINDOW(state->palette_window));
    return;
  }
  state->modal_open = true;
  GtkWidget* dlg = gtk_window_new();
  state->palette_window = dlg;
  gtk_window_set_title(GTK_WINDOW(dlg), "Renk Paleti & Tema (Ctrl+P)");
  gtk_window_set_transient_for(GTK_WINDOW(dlg), GTK_WINDOW(state->window));
  gtk_window_set_modal(GTK_WINDOW(dlg), TRUE);
  gtk_window_set_default_size(GTK_WINDOW(dlg), 540, 560);
  gtk_widget_add_css_class(dlg, "studio-dialog");

  GtkWidget* outer = gtk_box_new(GTK_ORIENTATION_VERTICAL, 10);
  gtk_widget_set_margin_top(outer, 14);
  gtk_widget_set_margin_bottom(outer, 14);
  gtk_widget_set_margin_start(outer, 16);
  gtk_widget_set_margin_end(outer, 16);

  GtkWidget* hdr = gtk_label_new("HAZIR TEMALAR");
  gtk_widget_add_css_class(hdr, "sidebar-title");
  gtk_widget_set_halign(hdr, GTK_ALIGN_START);
  gtk_box_append(GTK_BOX(outer), hdr);

  GtkWidget* preset_row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  gtk_box_append(GTK_BOX(outer), preset_row);

  GtkWidget* cust_hdr = gtk_label_new("ÖZEL SÖZDİZİMİ & EDİTÖR RENKLERİ (#HEX)");
  gtk_widget_add_css_class(cust_hdr, "sidebar-title");
  gtk_widget_set_halign(cust_hdr, GTK_ALIGN_START);
  gtk_widget_set_margin_top(cust_hdr, 6);
  gtk_box_append(GTK_BOX(outer), cust_hdr);

  struct ColorRow {
    const char* label;
    std::string* target;
    GtkWidget* entry;
  };
  struct PaletteCtx {
    IdeState* state;
    GtkWidget* dlg;
    std::vector<ColorRow> rows;
  };
  PaletteCtx* pctx = new PaletteCtx{state, dlg, {}};

  struct FieldDef { const char* label; std::string* ptr; };
  std::vector<FieldDef> fields = {
      {"Editör Arkaplanı", &state->theme.editor_bg},
      {"Editör Metni", &state->theme.editor_fg},
      {"Aktif Satır", &state->theme.current_line},
      {"Vurgu Rengi (Accent)", &state->theme.accent},
      {"Anahtar Kelimeler", &state->theme.keyword},
      {"Yerleşik / Kütüphaneler", &state->theme.builtin},
      {"Fonksiyonlar", &state->theme.func},
      {"Tipler / Sınıflar", &state->theme.type},
      {"Metinler (String)", &state->theme.str},
      {"Yorumlar (| ...)", &state->theme.comment},
      {"Sayılar", &state->theme.number},
      {"Operatörler", &state->theme.op},
      {"@Tag Dekoratörleri", &state->theme.tag},
  };

  refresh_palette_swatches(state);

  GtkWidget* scroll = gtk_scrolled_window_new();
  gtk_widget_set_vexpand(scroll, TRUE);
  GtkWidget* list_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
  gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(scroll), list_box);

  for (size_t idx = 0; idx < fields.size(); ++idx) {
    const auto& fd = fields[idx];
    GtkWidget* row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    GtkWidget* sw = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_widget_set_size_request(sw, 22, 22);
    gtk_widget_set_valign(sw, GTK_ALIGN_CENTER);
    std::string sw_cls = "sw-" + std::to_string(idx);
    gtk_widget_add_css_class(sw, sw_cls.c_str());

    GtkWidget* lbl = gtk_label_new(fd.label);
    gtk_widget_set_halign(lbl, GTK_ALIGN_START);
    gtk_widget_set_hexpand(lbl, TRUE);
    gtk_widget_add_css_class(lbl, "file-name");

    GtkWidget* ent = gtk_entry_new();
    gtk_editable_set_text(GTK_EDITABLE(ent), fd.ptr->c_str());
    gtk_widget_set_size_request(ent, 110, -1);

    pctx->rows.push_back({fd.label, fd.ptr, ent});

    struct RowChangeCtx {
      IdeState* state;
      std::string* target;
    };
    RowChangeCtx* rctx = new RowChangeCtx{state, fd.ptr};
    g_object_set_data_full(G_OBJECT(ent), "rctx", rctx,
                           [](gpointer p) { delete static_cast<RowChangeCtx*>(p); });
    g_signal_connect(ent, "changed",
                     G_CALLBACK(+[](GtkEditable* ed, gpointer data) {
                       RowChangeCtx* rc = static_cast<RowChangeCtx*>(data);
                       std::string v = trim_copy(gtk_editable_get_text(ed));
                       if (!v.empty() && v[0] != '#') v = "#" + v;
                       if (is_valid_hex_color(v)) {
                         *rc->target = v;
                         apply_theme_all(rc->state);
                       }
                     }),
                     rctx);

    gtk_box_append(GTK_BOX(row), sw);
    gtk_box_append(GTK_BOX(row), lbl);
    gtk_box_append(GTK_BOX(row), ent);
    gtk_box_append(GTK_BOX(list_box), row);
  }
  gtk_box_append(GTK_BOX(outer), scroll);

  auto presets = get_preset_themes();
  for (const ThemeColors& pr : presets) {
    GtkWidget* pbtn = gtk_button_new_with_label(pr.name.c_str());
    gtk_widget_add_css_class(pbtn, "crumb-chip");
    struct PresetBtnCtx { PaletteCtx* pctx; ThemeColors theme; };
    PresetBtnCtx* pb = new PresetBtnCtx{pctx, pr};
    g_object_set_data_full(G_OBJECT(pbtn), "pb", pb,
                           [](gpointer p) { delete static_cast<PresetBtnCtx*>(p); });
    g_signal_connect(pbtn, "clicked",
                     G_CALLBACK(+[](GtkButton*, gpointer data) {
                       PresetBtnCtx* c = static_cast<PresetBtnCtx*>(data);
                       c->pctx->state->theme = c->theme;
                       for (auto& r : c->pctx->rows) {
                         gtk_editable_set_text(GTK_EDITABLE(r.entry), r.target->c_str());
                       }
                       apply_theme_all(c->pctx->state);
                       set_status(c->pctx->state,
                                  (std::string("Tema: ") + c->theme.name).c_str(),
                                  "dot-ok");
                     }),
                     pb);
    gtk_box_append(GTK_BOX(preset_row), pbtn);
  }

  GtkWidget* foot = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  gtk_widget_set_margin_top(foot, 6);
  GtkWidget* reset_btn = gtk_button_new_with_label("Varsayılana Sıfırla");
  GtkWidget* sp = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_hexpand(sp, TRUE);
  GtkWidget* save_btn = gtk_button_new_with_label("Kaydet & Kapat");
  gtk_widget_add_css_class(save_btn, "run-btn");
  gtk_box_append(GTK_BOX(foot), reset_btn);
  gtk_box_append(GTK_BOX(foot), sp);
  gtk_box_append(GTK_BOX(foot), save_btn);
  gtk_box_append(GTK_BOX(outer), foot);

  gtk_window_set_child(GTK_WINDOW(dlg), outer);
  g_object_set_data_full(G_OBJECT(dlg), "pctx", pctx,
                         [](gpointer p) { delete static_cast<PaletteCtx*>(p); });

  g_signal_connect(reset_btn, "clicked",
                   G_CALLBACK(+[](GtkButton*, gpointer data) {
                     PaletteCtx* c = static_cast<PaletteCtx*>(data);
                     c->state->theme = ThemeColors();
                     for (auto& r : c->rows) {
                       gtk_editable_set_text(GTK_EDITABLE(r.entry), r.target->c_str());
                     }
                     apply_theme_all(c->state);
                     save_theme_to_disk(c->state->theme);
                     set_status(c->state, "Tema varsayılana sıfırlandı", "dot-ok");
                   }),
                   pctx);
  g_signal_connect(save_btn, "clicked",
                   G_CALLBACK(+[](GtkButton*, gpointer data) {
                     PaletteCtx* c = static_cast<PaletteCtx*>(data);
                     save_theme_to_disk(c->state->theme);
                     apply_theme_all(c->state);
                     c->state->modal_open = false;
                     c->state->palette_window = nullptr;
                     gtk_window_destroy(GTK_WINDOW(c->dlg));
                     set_status(c->state, "Renk paleti kaydedildi", "dot-ok");
                   }),
                   pctx);
  g_signal_connect(dlg, "close-request",
                   G_CALLBACK(+[](GtkWindow*, gpointer data) -> gboolean {
                     PaletteCtx* c = static_cast<PaletteCtx*>(data);
                     save_theme_to_disk(c->state->theme);
                     c->state->modal_open = false;
                     c->state->palette_window = nullptr;
                     return FALSE;
                   }),
                   pctx);

  GtkEventController* kctrl = gtk_event_controller_key_new();
  g_signal_connect(kctrl, "key-pressed",
                   G_CALLBACK(+[](GtkEventControllerKey*, guint kv, guint,
                                  GdkModifierType, gpointer data) -> gboolean {
                     if (kv == GDK_KEY_Escape) {
                       PaletteCtx* c = static_cast<PaletteCtx*>(data);
                       save_theme_to_disk(c->state->theme);
                       c->state->modal_open = false;
                       c->state->palette_window = nullptr;
                       gtk_window_destroy(GTK_WINDOW(c->dlg));
                       return TRUE;
                     }
                     return FALSE;
                   }),
                   pctx);
  gtk_widget_add_controller(dlg, kctrl);

  gtk_window_present(GTK_WINDOW(dlg));
}

static void run_project(IdeState* state);

static void save_async_done(GObject* source, GAsyncResult* result,
                            gpointer data) {
  SaveDialogContext* ctx = static_cast<SaveDialogContext*>(data);
  IdeState* state = ctx->state;
  GtkFileDialog* dialog = GTK_FILE_DIALOG(source);
  GError* error = nullptr;
  GFile* file = gtk_file_dialog_save_finish(dialog, result, &error);
  if (file) {
    char* path = g_file_get_path(file);
    if (path) {
      if (!g_str_has_suffix(path, ".oli") &&
          !g_str_has_suffix(path, ".olitin")) {
        char* named = g_strconcat(path, ".oli", nullptr);
        g_free(path);
        path = named;
      }
      if (save_tab(state, ctx->tab, path)) {
        if (ctx->run_after) run_project(state);
        else if (ctx->close_after) close_tab(state, ctx->tab);
      }
      g_free(path);
    }
    g_object_unref(file);
  } else if (error &&
             !g_error_matches(error, GTK_DIALOG_ERROR,
                              GTK_DIALOG_ERROR_CANCELLED)) {
    set_output(state, std::string("Kaydetme hatası:\n") + error->message + "\n",
               "stderr");
  }
  g_clear_error(&error);
  g_object_unref(dialog);
  delete ctx;
}

static void show_save_dialog(IdeState* state, EditorTab* tab,
                             bool run_after, bool close_after) {
  if (!tab) return;
  GtkFileDialog* dialog = gtk_file_dialog_new();
  gtk_file_dialog_set_title(dialog, "Olitin dosyasını kaydet");
  gtk_file_dialog_set_initial_name(
      dialog, tab->display_name ? tab->display_name : "main.oli");
  gtk_file_dialog_save(dialog, GTK_WINDOW(state->window), nullptr,
                       save_async_done,
                       new SaveDialogContext{state, tab, run_after, close_after});
}

static void open_async_done(GObject* source, GAsyncResult* result,
                            gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  GtkFileDialog* dialog = GTK_FILE_DIALOG(source);
  GError* error = nullptr;
  GFile* file = gtk_file_dialog_open_finish(dialog, result, &error);
  if (file) {
    char* path = g_file_get_path(file);
    if (path) {
      open_file(state, path);
      g_free(path);
    }
    g_object_unref(file);
  } else if (error &&
             !g_error_matches(error, GTK_DIALOG_ERROR,
                              GTK_DIALOG_ERROR_CANCELLED)) {
    set_output(state, std::string("Dosya açılamadı:\n") + error->message + "\n",
               "stderr");
  }
  g_clear_error(&error);
  g_object_unref(dialog);
}

static void show_open_dialog(IdeState* state) {
  GtkFileDialog* dialog = gtk_file_dialog_new();
  gtk_file_dialog_set_title(dialog, "Olitin dosyasını aç");
  gtk_file_dialog_open(dialog, GTK_WINDOW(state->window), nullptr,
                       open_async_done, state);
}

static void clear_file_list(IdeState* state) {
  GtkWidget* child = gtk_widget_get_first_child(state->file_list);
  while (child) {
    GtkWidget* next = gtk_widget_get_next_sibling(child);
    gtk_list_box_remove(GTK_LIST_BOX(state->file_list), child);
    child = next;
  }
}

static bool remove_path_recursive(const char* path) {
  if (!path) return false;
  if (g_file_test(path, G_FILE_TEST_IS_DIR)) {
    GDir* d = g_dir_open(path, 0, nullptr);
    if (d) {
      const char* nm;
      while ((nm = g_dir_read_name(d)) != nullptr) {
        char* child = g_build_filename(path, nm, nullptr);
        remove_path_recursive(child);
        g_free(child);
      }
      g_dir_close(d);
    }
    return g_rmdir(path) == 0;
  }
  return g_unlink(path) == 0;
}

static std::string get_active_explorer_target_dir(IdeState* state) {
  if (!state->project_folder) return "";
  if (!state->selected_explorer_path.empty()) {
    if (state->selected_explorer_is_dir &&
        g_file_test(state->selected_explorer_path.c_str(), G_FILE_TEST_IS_DIR)) {
      return state->selected_explorer_path;
    }
    char* parent = g_path_get_dirname(state->selected_explorer_path.c_str());
    if (parent && g_file_test(parent, G_FILE_TEST_IS_DIR)) {
      std::string out(parent);
      g_free(parent);
      return out;
    }
    g_free(parent);
  }
  return std::string(state->project_folder);
}

static void create_new_file_in_dir(IdeState* state, const std::string& target_dir) {
  if (target_dir.empty()) {
    char name[64];
    g_snprintf(name, sizeof(name), "yeni_%d.oli", state->untitled_counter++);
    EditorTab* tab =
        create_tab(state, nullptr, name, "print(\"Merhaba Olitin!\")\n", false);
    switch_to_tab(state, tab);
    return;
  }
  std::string sub = "Konum: " + target_dir + "\nYeni dosya adını girin (ör. player.oli):";
  show_input_dialog(
      state, "Yeni Dosya Oluştur (Ctrl+N)", sub.c_str(), "ornek.oli", "",
      "Oluştur", [state, target_dir](const std::string& raw_in) {
        std::string raw = raw_in;
        if (!g_str_has_suffix(raw.c_str(), ".oli") &&
            !g_str_has_suffix(raw.c_str(), ".olitin") &&
            raw.find('.') == std::string::npos) {
          raw += ".oli";
        }
        char* full = g_build_filename(target_dir.c_str(), raw.c_str(), nullptr);
        if (!g_file_test(full, G_FILE_TEST_EXISTS)) {
          GError* err = nullptr;
          const char* starter = "| Yeni Olitin dosyası\nprint(\"Merhaba Olitin!\")\n";
          if (!g_file_set_contents(full, starter, -1, &err)) {
            set_output(state,
                       std::string("Dosya oluşturulamadı:\n") +
                           (err ? err->message : "Bilinmeyen hata") + "\n",
                       "stderr");
            g_clear_error(&err);
            g_free(full);
            return;
          }
        }
        state->expanded_dirs.insert(target_dir);
        state->selected_explorer_path = full;
        state->selected_explorer_is_dir = false;
        refresh_file_list(state);
        open_file(state, full);
        g_free(full);
      });
}

static void create_new_folder_in_dir(IdeState* state, const std::string& target_dir) {
  if (target_dir.empty()) {
    set_status(state, "Klasör oluşturmak için önce bir proje klasörü açın (Ctrl+O -> K)",
               "dot-warn");
    return;
  }
  std::string sub = "Konum: " + target_dir + "\nYeni klasör adını girin:";
  show_input_dialog(
      state, "Yeni Klasör Oluştur (Ctrl+M)", sub.c_str(), "yeni_klasor", "",
      "Oluştur", [state, target_dir](const std::string& raw) {
        char* full = g_build_filename(target_dir.c_str(), raw.c_str(), nullptr);
        if (g_mkdir_with_parents(full, 0755) != 0) {
          set_status(state, "Klasör oluşturulamadı", "dot-err");
        } else {
          state->expanded_dirs.insert(target_dir);
          state->expanded_dirs.insert(full);
          state->selected_explorer_path = full;
          state->selected_explorer_is_dir = true;
          refresh_file_list(state);
          set_status(state, (std::string("Klasör oluşturuldu • ") + raw).c_str(),
                     "dot-ok");
        }
        g_free(full);
      });
}

static void rename_explorer_item(IdeState* state, const std::string& old_path) {
  if (old_path.empty() || !g_file_test(old_path.c_str(), G_FILE_TEST_EXISTS)) return;
  char* base_name = g_path_get_basename(old_path.c_str());
  char* parent_dir = g_path_get_dirname(old_path.c_str());
  std::string cur_name(base_name ? base_name : "");
  std::string pdir(parent_dir ? parent_dir : "");
  g_free(base_name);
  g_free(parent_dir);

  std::string sub = "Yeni ad girin (" + cur_name + "):";
  show_input_dialog(
      state, "Yeniden Adlandır (F2)", sub.c_str(), cur_name.c_str(),
      cur_name.c_str(), "Yeniden Adlandır",
      [state, old_path, pdir](const std::string& new_name) {
        char* new_full_c = g_build_filename(pdir.c_str(), new_name.c_str(), nullptr);
        std::string new_full(new_full_c ? new_full_c : "");
        g_free(new_full_c);
        if (new_full.empty() || new_full == old_path) return;
        if (g_rename(old_path.c_str(), new_full.c_str()) != 0) {
          set_status(state, "Yeniden adlandırılamadı", "dot-err");
          return;
        }
        for (EditorTab* tab : state->tabs) {
          if (!tab->file_path) continue;
          std::string tp(tab->file_path);
          if (tp == old_path) {
            g_free(tab->file_path);
            tab->file_path = g_strdup(new_full.c_str());
            g_free(tab->display_name);
            tab->display_name = g_path_get_basename(new_full.c_str());
            update_tab_visuals(state, tab);
          } else if (tp.size() > old_path.size() &&
                     tp.compare(0, old_path.size(), old_path) == 0 &&
                     (tp[old_path.size()] == '/' || tp[old_path.size()] == '\\')) {
            std::string updated = new_full + tp.substr(old_path.size());
            g_free(tab->file_path);
            tab->file_path = g_strdup(updated.c_str());
          }
        }
        if (state->expanded_dirs.count(old_path)) {
          state->expanded_dirs.erase(old_path);
          state->expanded_dirs.insert(new_full);
        }
        state->selected_explorer_path = new_full;
        refresh_file_list(state);
        update_breadcrumbs(state);
        set_status(state, (std::string("Yeniden adlandırıldı • ") + new_name).c_str(),
                   "dot-ok");
      });
}

static void delete_explorer_item(IdeState* state, const std::string& target_path) {
  if (target_path.empty() || !g_file_test(target_path.c_str(), G_FILE_TEST_EXISTS)) return;
  char* base_name = g_path_get_basename(target_path.c_str());
  bool is_dir = g_file_test(target_path.c_str(), G_FILE_TEST_IS_DIR);
  std::string msg = std::string("'") + (base_name ? base_name : target_path) + "'" +
                    (is_dir ? " klasörü ve içindeki tüm dosyalar silinsin mi?"
                            : " dosyası kalıcı olarak silinsin mi?");
  g_free(base_name);
  show_three_way_dialog(
      state, "Silmeyi Onayla", msg.c_str(), "Sil", nullptr,
      [state, target_path]() {
        if (remove_path_recursive(target_path.c_str())) {
          if (state->selected_explorer_path == target_path) {
            state->selected_explorer_path.clear();
            state->selected_explorer_is_dir = false;
          }
          state->expanded_dirs.erase(target_path);
          refresh_file_list(state);
          set_status(state, "Silindi", "dot-warn");
        } else {
          set_status(state, "Silinemedi", "dot-err");
        }
      },
      nullptr);
}

static void copy_path_to_clipboard(IdeState* state, const std::string& path) {
  if (path.empty()) return;
  gdk_clipboard_set_text(gdk_display_get_clipboard(gdk_display_get_default()),
                         path.c_str());
  set_status(state, (std::string("Yol kopyalandı • ") + path).c_str(), "dot-ok");
}

static void show_explorer_context_menu(IdeState* state, double x, double y,
                                       const std::string& target_path,
                                       bool has_target, bool is_dir) {
  if (state->explorer_ctx_popover) {
    gtk_popover_popdown(GTK_POPOVER(state->explorer_ctx_popover));
    gtk_widget_unparent(state->explorer_ctx_popover);
    state->explorer_ctx_popover = nullptr;
  }
  if (!state->project_folder) return;

  GtkWidget* pop = gtk_popover_new();
  gtk_popover_set_has_arrow(GTK_POPOVER(pop), FALSE);
  gtk_widget_set_parent(pop, state->file_list);
  GdkRectangle rect{static_cast<int>(x), static_cast<int>(y), 1, 1};
  gtk_popover_set_pointing_to(GTK_POPOVER(pop), &rect);
  state->explorer_ctx_popover = pop;

  GtkWidget* box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 4);
  gtk_widget_set_size_request(box, 195, -1);

  auto add_item = [&](const char* label, std::function<void()> fn) {
    GtkWidget* btn = gtk_button_new_with_label(label);
    gtk_widget_add_css_class(btn, "snippet-btn");
    gtk_widget_set_halign(btn, GTK_ALIGN_FILL);
    struct CtxFn { IdeState* state; GtkWidget* pop; std::function<void()> fn; };
    CtxFn* cf = new CtxFn{state, pop, std::move(fn)};
    g_object_set_data_full(G_OBJECT(btn), "cf", cf,
                           [](gpointer p) { delete static_cast<CtxFn*>(p); });
    g_signal_connect(btn, "clicked",
                     G_CALLBACK(+[](GtkButton*, gpointer data) {
                       CtxFn* c = static_cast<CtxFn*>(data);
                       auto f = c->fn;
                       gtk_popover_popdown(GTK_POPOVER(c->pop));
                       if (f) f();
                     }),
                     cf);
    gtk_box_append(GTK_BOX(box), btn);
  };

  if (has_target && is_dir) {
    add_item("Yeni Dosya Oluştur", [state, target_path]() {
      create_new_file_in_dir(state, target_path);
    });
    add_item("Yeni Klasör Oluştur", [state, target_path]() {
      create_new_folder_in_dir(state, target_path);
    });
    add_item("Yolu Kopyala", [state, target_path]() {
      copy_path_to_clipboard(state, target_path);
    });
    add_item("Yeniden Adlandır (F2)", [state, target_path]() {
      rename_explorer_item(state, target_path);
    });
    add_item("Sil", [state, target_path]() {
      delete_explorer_item(state, target_path);
    });
  } else if (has_target && !is_dir) {
    add_item("Aç", [state, target_path]() { open_file(state, target_path.c_str()); });
    add_item("Yolu Kopyala", [state, target_path]() {
      copy_path_to_clipboard(state, target_path);
    });
    add_item("Yeniden Adlandır (F2)", [state, target_path]() {
      rename_explorer_item(state, target_path);
    });
    add_item("Sil", [state, target_path]() {
      delete_explorer_item(state, target_path);
    });
  } else {
    std::string root(state->project_folder);
    add_item("Yeni Dosya Oluştur", [state, root]() {
      create_new_file_in_dir(state, root);
    });
    add_item("Yeni Klasör Oluştur", [state, root]() {
      create_new_folder_in_dir(state, root);
    });
    add_item("Proje Yolunu Kopyala", [state, root]() {
      copy_path_to_clipboard(state, root);
    });
  }

  gtk_popover_set_child(GTK_POPOVER(pop), box);
  gtk_popover_popup(GTK_POPOVER(pop));
}

static void on_explorer_right_click(GtkGestureClick*, int, double x, double y,
                                    gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (!state->project_folder) return;
  GtkListBoxRow* row =
      gtk_list_box_get_row_at_y(GTK_LIST_BOX(state->file_list), static_cast<int>(y));
  if (row) {
    const char* path = static_cast<const char*>(g_object_get_data(G_OBJECT(row), "path"));
    bool is_dir = g_object_get_data(G_OBJECT(row), "is_dir") != nullptr;
    if (path) {
      state->refreshing_files = true;
      gtk_list_box_select_row(GTK_LIST_BOX(state->file_list), row);
      state->refreshing_files = false;
      state->selected_explorer_path = path;
      state->selected_explorer_is_dir = is_dir;
      show_explorer_context_menu(state, x, y, path, true, is_dir);
      return;
    }
  }
  show_explorer_context_menu(state, x, y, "", false, false);
}

static void file_row_selected(GtkListBox*, GtkListBoxRow* row, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (state->refreshing_files || !row) return;
  const char* path =
      static_cast<const char*>(g_object_get_data(G_OBJECT(row), "path"));
  if (!path) return;
  bool is_dir = g_object_get_data(G_OBJECT(row), "is_dir") != nullptr;
  state->selected_explorer_path = path;
  state->selected_explorer_is_dir = is_dir;
  if (is_dir) {
    if (state->expanded_dirs.count(path)) state->expanded_dirs.erase(path);
    else state->expanded_dirs.insert(path);
    refresh_file_list(state);
  } else {
    open_file(state, path);
  }
}

static const char* icon_for_file(const char* name, const char*& css_out) {
  if (g_str_has_suffix(name, ".oli") || g_str_has_suffix(name, ".olitin")) {
    css_out = "fi-oli";
    return "text-x-script-symbolic";
  }
  if (g_str_has_suffix(name, ".cpp") || g_str_has_suffix(name, ".h") ||
      g_str_has_suffix(name, ".c") || g_str_has_suffix(name, ".py")) {
    css_out = "fi-code";
    return "applications-engineering-symbolic";
  }
  if (g_str_has_suffix(name, ".png") || g_str_has_suffix(name, ".jpg") ||
      g_str_has_suffix(name, ".svg")) {
    css_out = "fi-img";
    return "image-x-generic-symbolic";
  }
  css_out = "fi-gen";
  return "text-x-generic-symbolic";
}

static void refresh_file_list(IdeState* state) {
  state->refreshing_files = true;
  clear_file_list(state);

  if (!state->project_folder) {
    gtk_label_set_text(GTK_LABEL(state->folder_label), "PROJE AÇILMADI");
    gtk_label_set_text(GTK_LABEL(state->file_count_label), "0");
    GtkWidget* row = gtk_list_box_row_new();
    gtk_list_box_row_set_selectable(GTK_LIST_BOX_ROW(row), FALSE);
    GtkWidget* box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 8);
    gtk_widget_set_margin_top(box, 26);
    gtk_widget_set_margin_bottom(box, 26);
    gtk_widget_set_margin_start(box, 14);
    gtk_widget_set_margin_end(box, 14);
    GtkWidget* ic = gtk_image_new_from_icon_name("folder-open-symbolic");
    gtk_image_set_pixel_size(GTK_IMAGE(ic), 26);
    gtk_widget_add_css_class(ic, "empty-icon");
    GtkWidget* label =
        gtk_label_new("Bir proje klasörü aç\nveya üstten yeni dosya ekle.");
    gtk_label_set_justify(GTK_LABEL(label), GTK_JUSTIFY_CENTER);
    gtk_widget_add_css_class(label, "empty-hint");
    gtk_box_append(GTK_BOX(box), ic);
    gtk_box_append(GTK_BOX(box), label);
    gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row), box);
    gtk_list_box_append(GTK_LIST_BOX(state->file_list), row);
    state->refreshing_files = false;
    return;
  }

  char* base = g_path_get_basename(state->project_folder);
  gchar* valid_base = g_utf8_make_valid(base ? base : state->project_folder, -1);
  g_free(base);
  gtk_label_set_text(GTK_LABEL(state->folder_label), valid_base);
  g_free(valid_base);

  std::string filter =
      to_lower_copy(gtk_editable_get_text(GTK_EDITABLE(state->file_filter_entry)));

  struct TreeEntry {
    std::string name;
    std::string full_path;
    uint64_t size = 0;
    bool is_dir = false;
    int depth = 0;
  };
  std::vector<TreeEntry> entries;
  int total_files = 0;

  std::function<void(const char*, int)> walk_dir = [&](const char* dir_path, int depth) {
    if (depth > 8) return;
    GDir* d = g_dir_open(dir_path, 0, nullptr);
    if (!d) return;
    std::vector<TreeEntry> dirs;
    std::vector<TreeEntry> files;
    const char* name;
    while ((name = g_dir_read_name(d)) != nullptr) {
      if (name[0] == '.') continue;
      if (g_str_equal(name, "__pycache__") || g_str_equal(name, "node_modules")) continue;
      char* full = g_build_filename(dir_path, name, nullptr);
      if (g_file_test(full, G_FILE_TEST_IS_DIR)) {
        dirs.push_back({name, full, 0, true, depth});
      } else if (g_file_test(full, G_FILE_TEST_IS_REGULAR)) {
        GStatBuf st{};
        uint64_t sz = (g_stat(full, &st) == 0) ? static_cast<uint64_t>(st.st_size) : 0;
        if (is_supported_source_file(name, state->show_all_files) &&
            (filter.empty() || to_lower_copy(name).find(filter) != std::string::npos)) {
          files.push_back({name, full, sz, false, depth});
          ++total_files;
        }
      }
      g_free(full);
    }
    g_dir_close(d);

    auto by_name = [](const TreeEntry& a, const TreeEntry& b) {
      return to_lower_copy(a.name) < to_lower_copy(b.name);
    };
    std::sort(dirs.begin(), dirs.end(), by_name);
    std::sort(files.begin(), files.end(), by_name);

    for (const auto& de : dirs) {
      if (filter.empty() || to_lower_copy(de.name).find(filter) != std::string::npos) {
        entries.push_back(de);
      }
      if (!filter.empty() || state->expanded_dirs.count(de.full_path)) {
        walk_dir(de.full_path.c_str(), depth + 1);
      }
    }
    for (const auto& fe : files) {
      entries.push_back(fe);
    }
  };

  walk_dir(state->project_folder, 0);

  std::string count_str = std::to_string(total_files);
  gtk_label_set_text(GTK_LABEL(state->file_count_label), count_str.c_str());

  if (entries.empty()) {
    GtkWidget* row = gtk_list_box_row_new();
    gtk_list_box_row_set_selectable(GTK_LIST_BOX_ROW(row), FALSE);
    GtkWidget* label = gtk_label_new(filter.empty() ? "Klasör boş (Sağ tıkla yeni oluştur)"
                                                    : "Eşleşen dosya yok");
    gtk_widget_add_css_class(label, "empty-hint");
    gtk_widget_set_margin_top(label, 20);
    gtk_widget_set_margin_bottom(label, 20);
    gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row), label);
    gtk_list_box_append(GTK_LIST_BOX(state->file_list), row);
    state->refreshing_files = false;
    return;
  }

  GtkListBoxRow* to_select = nullptr;
  for (const TreeEntry& entry : entries) {
    GtkWidget* row = gtk_list_box_row_new();
    GtkWidget* box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    gtk_widget_set_margin_start(box, 8 + entry.depth * 14);
    gtk_widget_set_margin_end(box, 8);
    gtk_widget_set_margin_top(box, 5);
    gtk_widget_set_margin_bottom(box, 5);

    if (entry.is_dir) {
      bool expanded = state->expanded_dirs.count(entry.full_path) > 0;
      GtkWidget* chev = gtk_label_new(expanded ? "▾" : "▸");
      gtk_widget_add_css_class(chev, "crumb-sep");
      GtkWidget* icon = gtk_image_new_from_icon_name(
          expanded ? "folder-open-symbolic" : "folder-symbolic");
      gtk_image_set_pixel_size(GTK_IMAGE(icon), 14);
      gtk_widget_add_css_class(icon, "project-card-icon");
      gtk_box_append(GTK_BOX(box), chev);
      gtk_box_append(GTK_BOX(box), icon);
    } else {
      const char* ic_css = "fi-gen";
      GtkWidget* icon = nullptr;
      if (g_str_has_suffix(entry.name.c_str(), ".oli") ||
          g_str_has_suffix(entry.name.c_str(), ".olitin")) {
        ic_css = "fi-oli";
        icon = make_olitin_icon_widget(15);
      } else {
        icon = gtk_image_new_from_icon_name(
            icon_for_file(entry.name.c_str(), ic_css));
        gtk_image_set_pixel_size(GTK_IMAGE(icon), 14);
      }
      gtk_widget_add_css_class(icon, ic_css);
      gtk_box_append(GTK_BOX(box), icon);
    }

    gchar* valid_name = g_utf8_make_valid(entry.name.c_str(), -1);
    GtkWidget* label = gtk_label_new(valid_name);
    g_free(valid_name);
    gtk_widget_set_halign(label, GTK_ALIGN_START);
    gtk_label_set_xalign(GTK_LABEL(label), 0.0f);
    gtk_widget_set_hexpand(label, TRUE);
    gtk_label_set_single_line_mode(GTK_LABEL(label), TRUE);
    gtk_label_set_ellipsize(GTK_LABEL(label), PANGO_ELLIPSIZE_END);
    gtk_widget_add_css_class(label, "file-name");
    gtk_box_append(GTK_BOX(box), label);

    if (!entry.is_dir) {
      std::string sz_str = format_compact_bytes(entry.size);
      GtkWidget* size_lbl = gtk_label_new(sz_str.c_str());
      gtk_widget_add_css_class(size_lbl, "file-size-tag");
      gtk_box_append(GTK_BOX(box), size_lbl);
    }

    gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row), box);
    g_object_set_data_full(G_OBJECT(row), "path",
                           g_strdup(entry.full_path.c_str()), g_free);
    if (entry.is_dir) {
      g_object_set_data(G_OBJECT(row), "is_dir", GINT_TO_POINTER(1));
    }
    gtk_list_box_append(GTK_LIST_BOX(state->file_list), row);
    if (entry.full_path == state->selected_explorer_path) {
      to_select = GTK_LIST_BOX_ROW(row);
    }
  }
  if (to_select) {
    gtk_list_box_select_row(GTK_LIST_BOX(state->file_list), to_select);
  }
  state->refreshing_files = false;
}

static void folder_async_done(GObject* source, GAsyncResult* result,
                              gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  GtkFileDialog* dialog = GTK_FILE_DIALOG(source);
  GError* error = nullptr;
  GFile* file = gtk_file_dialog_select_folder_finish(dialog, result, &error);
  if (file) {
    char* path = g_file_get_path(file);
    if (path) {
      std::string chosen(path);
      g_free(path);
      request_open_folder_path(state, chosen);
    }
    g_object_unref(file);
  }
  g_clear_error(&error);
  g_object_unref(dialog);
}

static void show_folder_dialog(IdeState* state) {
  GtkFileDialog* dialog = gtk_file_dialog_new();
  gtk_file_dialog_set_title(dialog, "Olitin proje klasörünü aç");
  gtk_file_dialog_select_folder(dialog, GTK_WINDOW(state->window), nullptr,
                                folder_async_done, state);
}

static void on_create_new_file_confirmed(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  std::string raw =
      trim_copy(gtk_editable_get_text(GTK_EDITABLE(state->new_file_entry)));
  gtk_popover_popdown(GTK_POPOVER(state->new_file_popover));
  if (raw.empty()) return;

  if (!g_str_has_suffix(raw.c_str(), ".oli") &&
      !g_str_has_suffix(raw.c_str(), ".olitin") &&
      raw.find('.') == std::string::npos) {
    raw += ".oli";
  }

  if (!state->project_folder) {
    EditorTab* tab = create_tab(state, nullptr, raw.c_str(),
                                "print(\"Merhaba Olitin!\")\n", true);
    switch_to_tab(state, tab);
    return;
  }

  std::string tdir = get_active_explorer_target_dir(state);
  char* full = g_build_filename(tdir.c_str(), raw.c_str(), nullptr);
  if (!g_file_test(full, G_FILE_TEST_EXISTS)) {
    GError* error = nullptr;
    const char* starter = "| Yeni Olitin dosyası\nprint(\"Merhaba Olitin!\")\n";
    if (!g_file_set_contents(full, starter, -1, &error)) {
      set_output(state,
                 std::string("Dosya oluşturulamadı:\n") +
                     (error ? error->message : "Bilinmeyen hata") + "\n",
                 "stderr");
      g_clear_error(&error);
      g_free(full);
      return;
    }
  }
  refresh_file_list(state);
  open_file(state, full);
  g_free(full);
}

// ---------------------------------------------------------------------------
// Olitin Runtime Bulma, İndirme ve Canlı Akışlı Çalıştırma
// ---------------------------------------------------------------------------

static char* find_olitin_import_path(const char* start_path) {
  if (!start_path) return nullptr;
  char* directory = g_strdup(start_path);

  while (directory) {
    char* module_file =
        g_build_filename(directory, "src", "olitin", "__main__.py", nullptr);
    if (g_file_test(module_file, G_FILE_TEST_IS_REGULAR)) {
      g_free(module_file);
      char* import_path = g_build_filename(directory, "src", nullptr);
      g_free(directory);
      return import_path;
    }
    g_free(module_file);

    module_file =
        g_build_filename(directory, "olitin", "__main__.py", nullptr);
    if (g_file_test(module_file, G_FILE_TEST_IS_REGULAR)) {
      g_free(module_file);
      return directory;
    }
    g_free(module_file);

    char* parent = g_path_get_dirname(directory);
    if (g_str_equal(parent, directory)) {
      g_free(parent);
      g_free(directory);
      break;
    }
    g_free(directory);
    directory = parent;
  }
  return nullptr;
}

static void set_running_ui(IdeState* state, bool running) {
  if (state->shutting_down) return;
  gtk_widget_set_sensitive(state->run_button, running ? FALSE : TRUE);
  gtk_widget_set_sensitive(state->stop_button, running ? TRUE : FALSE);
}

static void ensure_console_visible(IdeState* state) {
  if (!state->console_visible) {
    state->console_visible = true;
    gtk_widget_set_visible(state->console_panel, TRUE);
    gtk_widget_add_css_class(state->rail_console_btn, "active-rail");
  }
}

static void maybe_finish_run(IdeState* state) {
  if (state->shutting_down) return;
  if (!state->process_exited || state->pending_streams > 0) return;

  gint64 elapsed_ms = (g_get_monotonic_time() - state->run_start_us) / 1000;
  char time_buf[64];
  if (elapsed_ms >= 1000) {
    g_snprintf(time_buf, sizeof(time_buf), "%.2f sn", elapsed_ms / 1000.0);
  } else {
    g_snprintf(time_buf, sizeof(time_buf), "%lld ms",
               static_cast<long long>(elapsed_ms));
  }

  if (state->stop_requested) {
    append_output(state, "\n■ İşlem durduruldu\n", "meta");
    set_status(state, "Durduruldu", "dot-warn");
    set_exec_meta(state, std::string("DURDURULDU • ") + time_buf, "meta-warn");
  } else if (!state->exit_signaled && state->exit_code == 0) {
    append_output(state,
                  std::string("\n✓ Tamamlandı (") + time_buf + ", çıkış 0)\n",
                  "ok");
    set_status(state, "Çalıştırma tamamlandı • Başarılı", "dot-ok");
    set_exec_meta(state, std::string("EXIT 0 • ") + time_buf, "meta-ok");
  } else {
    char status[128];
    g_snprintf(status, sizeof(status),
               "Çalıştırma tamamlandı • Çıkış kodu: %d", state->exit_code);
    append_output(state, std::string("\n✕ ") + status + " (" + time_buf + ")\n",
                  "stderr");
    set_status(state, status, "dot-err");
    char badge[64];
    g_snprintf(badge, sizeof(badge), "EXIT %d • %s", state->exit_code, time_buf);
    set_exec_meta(state, badge, "meta-err");
  }

  g_clear_object(&state->running_process);
  state->is_cloning = false;
  state->stop_requested = false;
  set_running_ui(state, false);
}

#ifndef _WIN32
static void on_stream_line_read(GObject* source, GAsyncResult* result,
                                gpointer data) {
  StreamContext* ctx = static_cast<StreamContext*>(data);
  IdeState* state = ctx->state;
  GDataInputStream* stream = G_DATA_INPUT_STREAM(source);
  gsize length = 0;
  GError* error = nullptr;
  char* line =
      g_data_input_stream_read_line_finish(stream, result, &length, &error);

  if (line) {
    if (!state->shutting_down) {
      std::string text(line, length);
      text += '\n';
      append_output(state, text, ctx->is_stderr ? "stderr" : "stdout");
    }
    g_free(line);
    g_data_input_stream_read_line_async(stream, G_PRIORITY_DEFAULT, nullptr,
                                        on_stream_line_read, ctx);
    return;
  }

  g_clear_error(&error);
  g_object_unref(stream);
  delete ctx;

  if (state->pending_streams > 0) --state->pending_streams;
  maybe_finish_run(state);
}

static void on_process_waited(GObject* source, GAsyncResult* result,
                              gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  GSubprocess* process = G_SUBPROCESS(source);
  GError* error = nullptr;
  g_subprocess_wait_finish(process, result, &error);
  g_clear_error(&error);

  state->process_exited = true;
  if (g_subprocess_get_if_exited(process)) {
    state->exit_signaled = false;
    state->exit_code = g_subprocess_get_exit_status(process);
  } else if (g_subprocess_get_if_signaled(process)) {
    state->exit_signaled = true;
    state->exit_code = g_subprocess_get_term_sig(process);
  } else {
    state->exit_signaled = false;
    state->exit_code = -1;
  }
  maybe_finish_run(state);
}
#endif

static std::string find_python_executable(const char* import_path) {
  // 1. Prefer Olitin's bundled Python (e.g. Current/python/python.exe on Windows)
  if (import_path && *import_path) {
    char* parent = g_path_get_dirname(import_path);
    if (parent) {
#ifdef _WIN32
      char* bundled = g_build_filename(parent, "python", "python.exe", nullptr);
#else
      char* bundled = g_build_filename(parent, "python", "bin", "python3", nullptr);
#endif
      if (g_file_test(bundled, G_FILE_TEST_IS_REGULAR)) {
        std::string res(bundled);
        g_free(bundled);
        g_free(parent);
        return res;
      }
      g_free(bundled);
      g_free(parent);
    }
  }
  // 2. Fall back to system Python in PATH
#ifdef _WIN32
  const char* candidates[] = {"python", "python3", nullptr};
#else
  const char* candidates[] = {"python3", "python", nullptr};
#endif
  for (int i = 0; candidates[i] != nullptr; ++i) {
    char* found = g_find_program_in_path(candidates[i]);
    if (found) {
      std::string res(found);
      g_free(found);
      return res;
    }
  }
#ifdef _WIN32
  return "python";
#else
  return "python3";
#endif
}

#ifdef _WIN32
struct WinPipeChunk {
  IdeState* state = nullptr;
  std::string text;
  bool is_stderr = false;
  bool is_eof = false;
};

struct WinExitMsg {
  IdeState* state = nullptr;
  int exit_code = 0;
};

static gboolean win_pipe_chunk_idle(gpointer data) {
  WinPipeChunk* msg = static_cast<WinPipeChunk*>(data);
  IdeState* state = msg->state;
  if (state && !state->shutting_down) {
    if (msg->is_eof) {
      --state->pending_streams;
      maybe_finish_run(state);
    } else if (!msg->text.empty()) {
      append_output(state, msg->text, msg->is_stderr ? "stderr" : "stdout");
    }
  }
  delete msg;
  return G_SOURCE_REMOVE;
}

static gboolean win_exit_idle(gpointer data) {
  WinExitMsg* msg = static_cast<WinExitMsg*>(data);
  IdeState* state = msg->state;
  if (state && !state->shutting_down) {
    state->win_proc_running = false;
    if (state->win_proc_handle) {
      CloseHandle(state->win_proc_handle);
      state->win_proc_handle = nullptr;
    }
    state->process_exited = true;
    state->exit_signaled = state->stop_requested;
    state->exit_code = msg->exit_code;
    maybe_finish_run(state);
  }
  delete msg;
  return G_SOURCE_REMOVE;
}

struct WinPipeThreadArgs {
  IdeState* state = nullptr;
  HANDLE pipe = nullptr;
  bool is_stderr = false;
};

static gpointer win_pipe_reader_thread(gpointer data) {
  WinPipeThreadArgs* args = static_cast<WinPipeThreadArgs*>(data);
  char buf[2048];
  DWORD nread = 0;
  while (ReadFile(args->pipe, buf, sizeof(buf) - 1, &nread, nullptr) && nread > 0) {
    buf[nread] = '\0';
    gchar* valid = g_utf8_make_valid(buf, static_cast<gssize>(nread));
    std::string cleaned;
    cleaned.reserve(nread);
    for (const char* p = valid; *p; ++p) {
      if (*p != '\r') cleaned += *p;
    }
    g_free(valid);
    g_idle_add(win_pipe_chunk_idle,
               new WinPipeChunk{args->state, std::move(cleaned), args->is_stderr, false});
  }
  CloseHandle(args->pipe);
  g_idle_add(win_pipe_chunk_idle, new WinPipeChunk{args->state, "", args->is_stderr, true});
  delete args;
  return nullptr;
}

struct WinWaitThreadArgs {
  IdeState* state = nullptr;
  HANDLE hproc = nullptr;
};

static gpointer win_wait_thread(gpointer data) {
  WinWaitThreadArgs* args = static_cast<WinWaitThreadArgs*>(data);
  WaitForSingleObject(args->hproc, INFINITE);
  DWORD code = 0;
  GetExitCodeProcess(args->hproc, &code);
  g_idle_add(win_exit_idle, new WinExitMsg{args->state, static_cast<int>(code)});
  delete args;
  return nullptr;
}

static std::wstring utf8_to_wide(const std::string& s) {
  if (s.empty()) return std::wstring();
  int n = MultiByteToWideChar(CP_UTF8, 0, s.c_str(), static_cast<int>(s.size()), nullptr, 0);
  if (n <= 0) return std::wstring();
  std::wstring out(static_cast<size_t>(n), L'\0');
  MultiByteToWideChar(CP_UTF8, 0, s.c_str(), static_cast<int>(s.size()), &out[0], n);
  return out;
}

static std::wstring quote_win_arg(const std::wstring& arg) {
  if (!arg.empty() && arg.find_first_of(L" \t\n\v\"") == std::wstring::npos) {
    return arg;
  }
  std::wstring out = L"\"";
  for (size_t i = 0; i < arg.size(); ++i) {
    size_t backslashes = 0;
    while (i < arg.size() && arg[i] == L'\\') { ++backslashes; ++i; }
    if (i == arg.size()) {
      out.append(backslashes * 2, L'\\');
      break;
    } else if (arg[i] == L'"') {
      out.append(backslashes * 2 + 1, L'\\');
      out.push_back(L'"');
    } else {
      out.append(backslashes, L'\\');
      out.push_back(arg[i]);
    }
  }
  out.push_back(L'"');
  return out;
}

static std::vector<wchar_t> build_win_env_block(const std::map<std::string, std::string>& overrides) {
  std::map<std::wstring, std::wstring> env_map;
  LPWCH env_str = GetEnvironmentStringsW();
  if (env_str) {
    const wchar_t* p = env_str;
    while (*p) {
      std::wstring entry(p);
      p += entry.size() + 1;
      size_t eq = entry.find(L'=');
      if (eq != std::wstring::npos && eq > 0) {
        env_map[entry.substr(0, eq)] = entry.substr(eq + 1);
      }
    }
    FreeEnvironmentStringsW(env_str);
  }
  for (const auto& kv : overrides) {
    std::wstring wk = utf8_to_wide(kv.first);
    std::wstring wv = utf8_to_wide(kv.second);
    for (auto it = env_map.begin(); it != env_map.end(); ) {
      if (_wcsicmp(it->first.c_str(), wk.c_str()) == 0) it = env_map.erase(it);
      else ++it;
    }
    env_map[wk] = wv;
  }
  std::vector<wchar_t> block;
  for (const auto& kv : env_map) {
    block.insert(block.end(), kv.first.begin(), kv.first.end());
    block.push_back(L'=');
    block.insert(block.end(), kv.second.begin(), kv.second.end());
    block.push_back(L'\0');
  }
  block.push_back(L'\0');
  return block;
}

static bool start_olitin_windows_hidden(IdeState* state,
                                        const std::vector<std::string>& argv_utf8,
                                        const char* working_directory,
                                        const std::map<std::string, std::string>& env_overrides,
                                        std::string& err_out) {
  SECURITY_ATTRIBUTES sa{};
  sa.nLength = sizeof(sa);
  sa.bInheritHandle = TRUE;
  sa.lpSecurityDescriptor = nullptr;

  HANDLE out_r = nullptr, out_w = nullptr;
  HANDLE err_r = nullptr, err_w = nullptr;
  if (!CreatePipe(&out_r, &out_w, &sa, 0) || !CreatePipe(&err_r, &err_w, &sa, 0)) {
    err_out = "Pipe oluşturulamadı.";
    if (out_r) CloseHandle(out_r);
    if (out_w) CloseHandle(out_w);
    if (err_r) CloseHandle(err_r);
    if (err_w) CloseHandle(err_w);
    return false;
  }
  SetHandleInformation(out_r, HANDLE_FLAG_INHERIT, 0);
  SetHandleInformation(err_r, HANDLE_FLAG_INHERIT, 0);

  std::wstring cmdline;
  for (size_t i = 0; i < argv_utf8.size(); ++i) {
    if (i > 0) cmdline += L" ";
    cmdline += quote_win_arg(utf8_to_wide(argv_utf8[i]));
  }
  std::vector<wchar_t> cmd_buf(cmdline.begin(), cmdline.end());
  cmd_buf.push_back(L'\0');

  std::wstring wcwd = working_directory ? utf8_to_wide(working_directory) : L"";
  std::vector<wchar_t> env_block = build_win_env_block(env_overrides);

  STARTUPINFOW si{};
  si.cb = sizeof(si);
  // CREATE_NO_WINDOW hides the console cleanly without hiding child GUI windows (space3d/Tkinter).
  si.dwFlags = STARTF_USESTDHANDLES;
  si.hStdOutput = out_w;
  si.hStdError = err_w;
  si.hStdInput = nullptr;

  PROCESS_INFORMATION pi{};
  BOOL ok = CreateProcessW(
      nullptr,
      cmd_buf.data(),
      nullptr,
      nullptr,
      TRUE,
      CREATE_NO_WINDOW | CREATE_UNICODE_ENVIRONMENT,
      env_block.data(),
      wcwd.empty() ? nullptr : wcwd.c_str(),
      &si,
      &pi);

  CloseHandle(out_w);
  CloseHandle(err_w);

  if (!ok) {
    DWORD ec = GetLastError();
    CloseHandle(out_r);
    CloseHandle(err_r);
    err_out = "CreateProcessW hatası (kod " + std::to_string(ec) + ")";
    return false;
  }

  CloseHandle(pi.hThread);
  state->win_proc_handle = pi.hProcess;
  state->win_proc_running = true;
  state->pending_streams = 2;
  state->process_exited = false;
  state->stop_requested = false;
  state->is_cloning = false;
  state->run_start_us = g_get_monotonic_time();

  g_thread_unref(g_thread_new("olitin-out", win_pipe_reader_thread,
                              new WinPipeThreadArgs{state, out_r, false}));
  g_thread_unref(g_thread_new("olitin-err", win_pipe_reader_thread,
                              new WinPipeThreadArgs{state, err_r, true}));
  g_thread_unref(g_thread_new("olitin-wait", win_wait_thread,
                              new WinWaitThreadArgs{state, pi.hProcess}));
  return true;
}
#endif

static bool is_process_running(IdeState* state) {
#ifdef _WIN32
  if (state->win_proc_running) return true;
#endif
  return state->running_process != nullptr;
}

static void start_olitin(IdeState* state, const char* file_path,
                         const char* working_directory,
                         const char* import_path) {
  ensure_console_visible(state);
  if (state->console_stack) gtk_stack_set_visible_child_name(GTK_STACK(state->console_stack), "terminal");
  state->showing_problems = false;
  if (state->console_tab_btn && state->problems_tab_btn) {
    gtk_widget_add_css_class(state->console_tab_btn, "active-crumb");
    gtk_widget_remove_css_class(state->problems_tab_btn, "active-crumb");
  }

  const char* existing_pythonpath = g_getenv("PYTHONPATH");
  std::string pythonpath(import_path ? import_path : "");
  if (existing_pythonpath && *existing_pythonpath) {
    if (!pythonpath.empty()) pythonpath += G_SEARCHPATH_SEPARATOR;
    pythonpath += existing_pythonpath;
  }

#ifdef _WIN32
  std::map<std::string, std::string> env_ov;
  env_ov["PYTHONUNBUFFERED"] = "1";
  env_ov["PYTHONUTF8"] = "1";
  env_ov["PYTHONIOENCODING"] = "utf-8";
  std::vector<std::string> argv_cmd;
  if (import_path && *import_path) {
    env_ov["PYTHONPATH"] = pythonpath;
    std::string py_exe = find_python_executable(import_path);
    argv_cmd = {py_exe, "-m", "olitin", "run", std::string(file_path)};
  } else {
    char* olitin_cli = g_find_program_in_path("olitin");
    std::string cli_cmd(olitin_cli ? olitin_cli : "olitin");
    g_free(olitin_cli);
    argv_cmd = {cli_cmd, "run", std::string(file_path)};
  }

  char* basename = g_path_get_basename(file_path);
  set_output(state, std::string("❯ olitin run ") + (basename ? basename : file_path) + "\n\n", "cmd");
  g_free(basename);

  std::string err_msg;
  if (!start_olitin_windows_hidden(state, argv_cmd, working_directory, env_ov, err_msg)) {
    set_output(state, "Olitin başlatılamadı:\n" + err_msg + "\n", "stderr");
    set_status(state, "Başlatma hatası", "dot-err");
    set_exec_meta(state, "HATA", "meta-err");
    return;
  }
  set_status(state, "Çalışıyor • Olitin", "dot-run");
  set_exec_meta(state, "ÇALIŞIYOR", "meta-warn");
  set_running_ui(state, true);
#else
  GSubprocessLauncher* launcher = g_subprocess_launcher_new(
      static_cast<GSubprocessFlags>(G_SUBPROCESS_FLAGS_STDOUT_PIPE |
                                     G_SUBPROCESS_FLAGS_STDERR_PIPE));
  g_subprocess_launcher_set_cwd(launcher, working_directory);
  g_subprocess_launcher_setenv(launcher, "PYTHONUNBUFFERED", "1", TRUE);
  g_subprocess_launcher_setenv(launcher, "PYTHONUTF8", "1", TRUE);
  g_subprocess_launcher_setenv(launcher, "PYTHONIOENCODING", "utf-8", TRUE);

  GError* error = nullptr;
  GSubprocess* process = nullptr;

  if (import_path && *import_path) {
    g_subprocess_launcher_setenv(launcher, "PYTHONPATH", pythonpath.c_str(), TRUE);
    std::string py_exe = find_python_executable(import_path);
    process = g_subprocess_launcher_spawn(
        launcher, &error, py_exe.c_str(), "-m", "olitin", "run", file_path,
        nullptr);
  } else {
    char* olitin_cli = g_find_program_in_path("olitin");
    std::string cli_cmd(olitin_cli ? olitin_cli : "olitin");
    g_free(olitin_cli);
    process = g_subprocess_launcher_spawn(
        launcher, &error, cli_cmd.c_str(), "run", file_path, nullptr);
  }
  g_object_unref(launcher);

  if (!process) {
    set_output(state,
               std::string("Olitin başlatılamadı:\n") +
                   (error ? error->message : "Bilinmeyen hata") + "\n",
               "stderr");
    set_status(state, "Başlatma hatası", "dot-err");
    set_exec_meta(state, "HATA", "meta-err");
    g_clear_error(&error);
    return;
  }

  state->running_process = process;
  state->pending_streams = 2;
  state->process_exited = false;
  state->stop_requested = false;
  state->is_cloning = false;
  state->run_start_us = g_get_monotonic_time();

  char* basename = g_path_get_basename(file_path);
  set_output(state, std::string("❯ olitin run ") + basename + "\n\n", "cmd");
  g_free(basename);

  set_status(state, "Çalışıyor • Olitin", "dot-run");
  set_exec_meta(state, "ÇALIŞIYOR", "meta-warn");
  set_running_ui(state, true);

  GDataInputStream* out_stream =
      g_data_input_stream_new(g_subprocess_get_stdout_pipe(process));
  GDataInputStream* err_stream =
      g_data_input_stream_new(g_subprocess_get_stderr_pipe(process));

  g_data_input_stream_read_line_async(out_stream, G_PRIORITY_DEFAULT, nullptr,
                                      on_stream_line_read,
                                      new StreamContext{state, false});
  g_data_input_stream_read_line_async(err_stream, G_PRIORITY_DEFAULT, nullptr,
                                      on_stream_line_read,
                                      new StreamContext{state, true});
  g_subprocess_wait_async(process, nullptr, on_process_waited, state);
#endif
}

static void clone_done(GObject* source, GAsyncResult* result, gpointer data) {
  CloneContext* context = static_cast<CloneContext*>(data);
  IdeState* state = context->state;
  GSubprocess* process = G_SUBPROCESS(source);
  GError* error = nullptr;
  char* stdout_text = nullptr;
  char* stderr_text = nullptr;
  gboolean communicated = g_subprocess_communicate_utf8_finish(
      process, result, &stdout_text, &stderr_text, &error);
  bool succeeded = communicated && g_subprocess_get_if_exited(process) &&
                   g_subprocess_get_exit_status(process) == 0;

  g_clear_object(&state->running_process);
  state->is_cloning = false;

  if (!state->shutting_down) {
    if (!succeeded) {
      std::string message =
          "Olitin indirilemedi. İnternet ve git kurulumunu kontrol edin.\n";
      if (error) message += error->message;
      if (stderr_text && *stderr_text)
        message += std::string("\n") + stderr_text;
      set_output(state, message + "\n", "stderr");
      set_status(state, "Olitin indirilemedi", "dot-err");
      set_exec_meta(state, "İNDİRME HATASI", "meta-err");
      set_running_ui(state, false);
    } else {
      char* import_path = find_olitin_import_path(context->repository_path);
      if (!import_path) {
        set_output(state, "İndirme tamamlandı ancak Olitin paketi bulunamadı.\n",
                   "stderr");
        set_status(state, "Olitin kurulumu tamamlanamadı", "dot-err");
        set_exec_meta(state, "PAKET YOK", "meta-err");
        set_running_ui(state, false);
      } else {
        append_output(state, "Olitin indirildi. Program başlatılıyor...\n",
                      "ok");
        start_olitin(state, context->file_path, context->working_directory,
                     import_path);
        g_free(import_path);
      }
    }
  }

  g_free(stdout_text);
  g_free(stderr_text);
  g_clear_error(&error);
  g_free(context->file_path);
  g_free(context->working_directory);
  g_free(context->repository_path);
  delete context;
}

static void download_olitin(IdeState* state, const char* file_path,
                            const char* working_directory) {
  ensure_console_visible(state);
  char* data_directory = g_build_filename(g_get_user_data_dir(),
                                          "olitin-studio", "runtime", nullptr);
  char* repository_path = g_build_filename(data_directory, "olitin", nullptr);
  g_mkdir_with_parents(data_directory, 0700);
  g_free(data_directory);

  set_output(state,
             "Olitin bu bilgisayarda bulunamadı.\nİlk kullanım için resmi "
             "depodan indiriliyor...\n",
             "meta");
  set_status(state, "Olitin indiriliyor...", "dot-run");
  set_exec_meta(state, "İNDİRİLİYOR", "meta-warn");
  set_running_ui(state, true);

  CloneContext* context = new CloneContext{
      state, g_strdup(file_path), g_strdup(working_directory),
      g_strdup(repository_path)};

  GSubprocessLauncher* launcher = g_subprocess_launcher_new(
      static_cast<GSubprocessFlags>(G_SUBPROCESS_FLAGS_STDOUT_PIPE |
                                     G_SUBPROCESS_FLAGS_STDERR_PIPE));
  GError* error = nullptr;
  GSubprocess* process = g_subprocess_launcher_spawn(
      launcher, &error, "git", "clone", "--depth", "1", "--quiet",
      "https://github.com/TOLETPOMPASI-Stocking/olitin.git", repository_path,
      nullptr);
  g_object_unref(launcher);
  g_free(repository_path);

  if (!process) {
    set_output(state,
               std::string("Olitin indirilemedi. Git gerekli:\n") +
                   (error ? error->message : "Bilinmeyen hata") + "\n",
               "stderr");
    set_status(state, "Git bulunamadı", "dot-err");
    set_exec_meta(state, "GIT YOK", "meta-err");
    set_running_ui(state, false);
    g_clear_error(&error);
    g_free(context->file_path);
    g_free(context->working_directory);
    g_free(context->repository_path);
    delete context;
    return;
  }

  state->running_process = process;
  state->is_cloning = true;
  g_subprocess_communicate_utf8_async(process, nullptr, nullptr, clone_done,
                                      context);
}

static bool reload_tab_from_disk_if_changed(IdeState* state, EditorTab* tab) {
  if (!state || !tab || !tab->file_path || tab->dirty) return false;
  if (!g_file_test(tab->file_path, G_FILE_TEST_IS_REGULAR)) return false;

  gchar* contents = nullptr;
  gsize length = 0;
  if (!g_file_get_contents(tab->file_path, &contents, &length, nullptr)) {
    return false;
  }
  gchar* valid = g_utf8_make_valid(contents ? contents : "", static_cast<gssize>(length));
  g_free(contents);
  std::string disk_text(valid ? valid : "");
  g_free(valid);

  if (disk_text == tab->saved_content) {
    return false;
  }

  // External change detected on disk while tab was clean -> reload silently!
  bool prev_sw = state->switching_tab;
  state->switching_tab = true;
  gtk_text_buffer_set_text(tab->buffer, disk_text.c_str(), -1);
  tab->saved_content = disk_text;
  tab->dirty = false;
  state->switching_tab = prev_sw;

  update_tab_visuals(state, tab);
  if (tab == state->active_tab) {
    rehighlight_tab(state, tab);
    update_cursor_ui(state);
    schedule_diagnostics(state, true);
  }
  set_status(state, tr(state, "Dosya diskten yenilendi", "File reloaded from disk"), "dot-ok");
  return true;
}

static void run_project(IdeState* state) {
  if (is_process_running(state) || !state->active_tab) return;
  if (!state->active_tab->file_path) {
    show_save_dialog(state, state->active_tab, true);
    return;
  }
  if (state->active_tab->dirty ||
      !g_file_test(state->active_tab->file_path, G_FILE_TEST_IS_REGULAR)) {
    if (!save_tab(state, state->active_tab, state->active_tab->file_path)) return;
  } else {
    reload_tab_from_disk_if_changed(state, state->active_tab);
  }

  if (!state->project_folder) {
    state->project_folder = g_path_get_dirname(state->active_tab->file_path);
    refresh_file_list(state);
    update_breadcrumbs(state);
  }

  char* import_path = find_olitin_import_path(state->project_folder);
  if (!import_path) {
    std::string exe_dir = get_executable_dir();
    if (!exe_dir.empty()) {
      import_path = find_olitin_import_path(exe_dir.c_str());
    }
  }
  if (!import_path) {
    char* runtime_path = g_build_filename(
        g_get_user_data_dir(), "olitin-studio", "runtime", "olitin", nullptr);
    import_path = find_olitin_import_path(runtime_path);
    g_free(runtime_path);
  }
  if (!import_path) {
    // Check if Olitin is already installed system-wide (`olitin` / `olitin.exe` in PATH)
    char* sys_olitin = g_find_program_in_path("olitin");
    if (sys_olitin) {
      g_free(sys_olitin);
      start_olitin(state, state->active_tab->file_path, state->project_folder,
                   nullptr);
      return;
    }
    download_olitin(state, state->active_tab->file_path,
                    state->project_folder);
    return;
  }

  start_olitin(state, state->active_tab->file_path, state->project_folder,
               import_path);
  g_free(import_path);
}

static void stop_project(IdeState* state) {
#ifdef _WIN32
  if (state->win_proc_running && state->win_proc_handle) {
    state->stop_requested = true;
    TerminateProcess(state->win_proc_handle, 1);
    set_status(state, "Durduruluyor...", "dot-warn");
    return;
  }
#endif
  if (state->running_process) {
    state->stop_requested = true;
    g_subprocess_force_exit(state->running_process);
    set_status(state, "Durduruluyor...", "dot-warn");
  }
}

// ---------------------------------------------------------------------------
// Satır İçi Arama
// ---------------------------------------------------------------------------

static void clear_search_hits(IdeState* state) {
  if (!state->active_tab) return;
  GtkTextIter start, end;
  gtk_text_buffer_get_bounds(state->active_tab->buffer, &start, &end);
  gtk_text_buffer_remove_tag_by_name(state->active_tab->buffer, "search_hit",
                                     &start, &end);
}

static int highlight_all_matches(IdeState* state, const char* query) {
  clear_search_hits(state);
  if (!state->active_tab || !query || !*query) return 0;

  GtkTextBuffer* buffer = state->active_tab->buffer;
  GtkTextIter iter, ms, me;
  gtk_text_buffer_get_start_iter(buffer, &iter);
  int count = 0;

  while (gtk_text_iter_forward_search(&iter, query,
                                      GTK_TEXT_SEARCH_CASE_INSENSITIVE, &ms,
                                      &me, nullptr)) {
    gtk_text_buffer_apply_tag_by_name(buffer, "search_hit", &ms, &me);
    ++count;
    iter = me;
  }
  return count;
}

static void find_next(IdeState* state, bool backwards) {
  if (!state->active_tab) return;
  const char* query = gtk_editable_get_text(GTK_EDITABLE(state->find_entry));
  if (!query || !*query) {
    gtk_label_set_text(GTK_LABEL(state->find_count_label), "0 sonuç");
    clear_search_hits(state);
    return;
  }

  int total = highlight_all_matches(state, query);
  if (total == 0) {
    gtk_label_set_text(GTK_LABEL(state->find_count_label), "0 sonuç");
    return;
  }

  GtkTextBuffer* buffer = state->active_tab->buffer;
  GtkTextIter sel_start, sel_end, ms, me;
  gtk_text_buffer_get_selection_bounds(buffer, &sel_start, &sel_end);

  bool found = false;
  if (backwards) {
    found = gtk_text_iter_backward_search(&sel_start, query,
                                          GTK_TEXT_SEARCH_CASE_INSENSITIVE, &ms,
                                          &me, nullptr);
    if (!found) {
      GtkTextIter end_it;
      gtk_text_buffer_get_end_iter(buffer, &end_it);
      found = gtk_text_iter_backward_search(
          &end_it, query, GTK_TEXT_SEARCH_CASE_INSENSITIVE, &ms, &me, nullptr);
    }
  } else {
    found = gtk_text_iter_forward_search(
        &sel_end, query, GTK_TEXT_SEARCH_CASE_INSENSITIVE, &ms, &me, nullptr);
    if (!found) {
      GtkTextIter start_it;
      gtk_text_buffer_get_start_iter(buffer, &start_it);
      found = gtk_text_iter_forward_search(&start_it, query,
                                           GTK_TEXT_SEARCH_CASE_INSENSITIVE,
                                           &ms, &me, nullptr);
    }
  }

  if (found) {
    gtk_text_buffer_select_range(buffer, &ms, &me);
    gtk_text_view_scroll_to_iter(GTK_TEXT_VIEW(state->text_view), &ms, 0.15,
                                 FALSE, 0.0, 0.0);
    int index = 0;
    GtkTextIter scan, sm, em;
    gtk_text_buffer_get_start_iter(buffer, &scan);
    while (gtk_text_iter_forward_search(&scan, query,
                                        GTK_TEXT_SEARCH_CASE_INSENSITIVE, &sm,
                                        &em, nullptr)) {
      ++index;
      if (gtk_text_iter_equal(&sm, &ms)) break;
      scan = em;
    }
    char buf[48];
    g_snprintf(buf, sizeof(buf), "%d / %d", index, total);
    gtk_label_set_text(GTK_LABEL(state->find_count_label), buf);
  }
}

static void on_find_query_changed(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  const char* query = gtk_editable_get_text(GTK_EDITABLE(state->find_entry));
  int total = highlight_all_matches(state, query);
  char buf[48];
  if (!query || !*query) {
    gtk_label_set_text(GTK_LABEL(state->find_count_label), "0 sonuç");
  } else {
    g_snprintf(buf, sizeof(buf), "%d sonuç", total);
    gtk_label_set_text(GTK_LABEL(state->find_count_label), buf);
  }
}

static void replace_current(IdeState* state) {
  if (!state->active_tab) return;
  const char* query = gtk_editable_get_text(GTK_EDITABLE(state->find_entry));
  const char* repl = gtk_editable_get_text(GTK_EDITABLE(state->replace_entry));
  if (!query || !*query) return;

  GtkTextBuffer* buffer = state->active_tab->buffer;
  GtkTextIter s, e;
  if (gtk_text_buffer_get_selection_bounds(buffer, &s, &e)) {
    char* sel = gtk_text_buffer_get_text(buffer, &s, &e, FALSE);
    bool match = sel && (to_lower_copy(sel) == to_lower_copy(query));
    g_free(sel);
    if (match) {
      gtk_text_buffer_begin_user_action(buffer);
      gtk_text_buffer_delete(buffer, &s, &e);
      gtk_text_buffer_insert(buffer, &s, repl ? repl : "", -1);
      gtk_text_buffer_end_user_action(buffer);
      find_next(state, false);
      return;
    }
  }
  find_next(state, false);
  if (gtk_text_buffer_get_selection_bounds(buffer, &s, &e)) {
    gtk_text_buffer_begin_user_action(buffer);
    gtk_text_buffer_delete(buffer, &s, &e);
    gtk_text_buffer_insert(buffer, &s, repl ? repl : "", -1);
    gtk_text_buffer_end_user_action(buffer);
    find_next(state, false);
  }
}

static void replace_all(IdeState* state) {
  if (!state->active_tab) return;
  const char* query = gtk_editable_get_text(GTK_EDITABLE(state->find_entry));
  const char* repl_c = gtk_editable_get_text(GTK_EDITABLE(state->replace_entry));
  if (!query || !*query) return;
  std::string repl(repl_c ? repl_c : "");

  GtkTextBuffer* buffer = state->active_tab->buffer;
  GtkTextIter iter, ms, me;
  gtk_text_buffer_get_start_iter(buffer, &iter);
  int count = 0;

  gtk_text_buffer_begin_user_action(buffer);
  while (gtk_text_iter_forward_search(&iter, query,
                                      GTK_TEXT_SEARCH_CASE_INSENSITIVE, &ms,
                                      &me, nullptr)) {
    gint start_off = gtk_text_iter_get_offset(&ms);
    gtk_text_buffer_delete(buffer, &ms, &me);
    gtk_text_buffer_get_iter_at_offset(buffer, &ms, start_off);
    gtk_text_buffer_insert(buffer, &ms, repl.c_str(), -1);
    gint repl_chars = static_cast<gint>(g_utf8_strlen(repl.c_str(), -1));
    gtk_text_buffer_get_iter_at_offset(buffer, &iter, start_off + repl_chars);
    ++count;
  }
  gtk_text_buffer_end_user_action(buffer);

  on_find_query_changed(state->find_entry, state);
  std::string msg = std::to_string(count) + " eşleşme değiştirildi";
  set_status(state, msg.c_str(), count > 0 ? "dot-ok" : "dot-warn");
}

static void toggle_find_bar(IdeState* state, bool force_show = false,
                            bool with_replace = false) {
  bool cur_vis = gtk_widget_get_visible(state->find_bar) != FALSE;
  bool next = force_show ? true : !cur_vis;
  if (!force_show && cur_vis && with_replace && !state->replace_visible) {
    next = true;
  }
  gtk_widget_set_visible(state->find_bar, next ? TRUE : FALSE);
  if (next) {
    state->replace_visible = with_replace;
    if (state->replace_row) {
      gtk_widget_set_visible(state->replace_row, with_replace ? TRUE : FALSE);
    }
    gtk_widget_add_css_class(state->rail_search_btn, "active-rail");
    if (state->active_tab) {
      GtkTextIter s, e;
      if (gtk_text_buffer_get_selection_bounds(state->active_tab->buffer, &s, &e)) {
        char* sel = gtk_text_buffer_get_text(state->active_tab->buffer, &s, &e, FALSE);
        if (sel && *sel && std::strlen(sel) < 80 && !std::strchr(sel, '\n')) {
          gtk_editable_set_text(GTK_EDITABLE(state->find_entry), sel);
        }
        g_free(sel);
      }
    }
    const char* cur_q = gtk_editable_get_text(GTK_EDITABLE(state->find_entry));
    if (with_replace && cur_q && *cur_q && state->replace_entry) {
      gtk_widget_grab_focus(state->replace_entry);
    } else {
      gtk_widget_grab_focus(state->find_entry);
      gtk_editable_select_region(GTK_EDITABLE(state->find_entry), 0, -1);
    }
    on_find_query_changed(state->find_entry, state);
  } else {
    state->replace_visible = false;
    if (state->replace_row) gtk_widget_set_visible(state->replace_row, FALSE);
    gtk_widget_remove_css_class(state->rail_search_btn, "active-rail");
    clear_search_hits(state);
    gtk_widget_grab_focus(state->text_view);
  }
}

// ---------------------------------------------------------------------------
// Yerleşik Otomatik Tamamlama (Autocomplete / IntelliSense)
// ---------------------------------------------------------------------------

static void hide_autocomplete(IdeState* state) {
  if (!state) return;
  state->ac_visible = false;
  state->ac_items.clear();
  if (state->ac_popover && gtk_widget_get_visible(state->ac_popover)) {
    gtk_popover_popdown(GTK_POPOVER(state->ac_popover));
  }
}

static void accept_autocomplete(IdeState* state, int index = -1) {
  if (!state || !state->ac_visible || !state->active_tab) return;
  int idx = (index >= 0) ? index : state->ac_selected;
  if (idx < 0 || idx >= static_cast<int>(state->ac_items.size())) {
    hide_autocomplete(state);
    return;
  }
  std::string ins = state->ac_items[static_cast<size_t>(idx)].label;
  gint rstart = state->ac_replace_start;
  gint rend = state->ac_replace_end;
  hide_autocomplete(state);

  GtkTextBuffer* buf = state->active_tab->buffer;
  GtkTextIter a, b;
  gtk_text_buffer_get_iter_at_offset(buf, &a, rstart);
  gtk_text_buffer_get_iter_at_offset(buf, &b, rend);

  state->ac_inserting = true;
  gtk_text_buffer_begin_user_action(buf);
  gtk_text_buffer_delete(buf, &a, &b);
  gtk_text_buffer_get_iter_at_offset(buf, &a, rstart);
  gtk_text_buffer_insert(buf, &a, ins.c_str(), -1);
  gtk_text_buffer_end_user_action(buf);
  state->ac_inserting = false;

  rehighlight_tab(state, state->active_tab);
  update_cursor_ui(state);
  gtk_widget_grab_focus(state->text_view);
}

static void ac_select_index(IdeState* state, int idx) {
  if (!state || state->ac_items.empty()) return;
  int n = static_cast<int>(state->ac_items.size());
  if (idx < 0) idx = n - 1;
  if (idx >= n) idx = 0;
  state->ac_selected = idx;
  if (state->ac_list) {
    GtkListBoxRow* row = gtk_list_box_get_row_at_index(GTK_LIST_BOX(state->ac_list), idx);
    if (row) gtk_list_box_select_row(GTK_LIST_BOX(state->ac_list), row);
  }
}

static void on_ac_row_activated(GtkListBox*, GtkListBoxRow* row, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (!row) return;
  int idx = gtk_list_box_row_get_index(row);
  accept_autocomplete(state, idx);
}

static std::vector<std::string> get_member_completions(const std::string& owner) {
  static const std::map<std::string, std::vector<std::string>> kMembers = {
      {"space3d", {"Scene", "Mesh", "Vec3", "Vec2", "Material", "MouseBehavior",
                   "Texture", "Skybox", "Sound", "playSound", "weld", "link",
                   "Frame", "TextLabel", "TextButton", "ImageLabel", "ImageButton",
                   "ProgressBar", "TextBox", "ScrollingFrame", "BillboardGui",
                   "UIListLayout", "UIGridLayout", "UICorner", "UIStroke", "UIShadow",
                   "UIPadding", "UIGradient", "UIScale", "UIAspectRatioConstraint",
                   "ParticleEmitter2D", "ParticleEmitter3D", "backend"}},
      {"Mesh", {"cube", "box", "pyramid", "sphere", "plane", "cylinder",
                "load", "loadOBJ", "loadFBX", "loadGLTF", "loadSTL", "loadPLY"}},
      {"Material", {"None", "Smooth", "Neon", "Shiny", "Straight", "Glass", "Metal"}},
      {"MouseBehavior", {"Default", "LockCenter", "LockCurrent"}},
      {"Texture", {"load", "solid", "checker", "animated"}},
      {"glide", {"create", "value", "eval", "lerp", "Style", "Direction", "Glide"}},
      {"math", {"pi", "huge", "e", "tau", "abs", "acos", "asin", "atan", "atan2",
                "ceil", "clamp", "cos", "deg", "exp", "floor", "lerp", "log",
                "map", "max", "min", "noise", "pow", "rad", "random", "round",
                "sign", "sin", "sqrt", "tan"}},
      {"table", {"insert", "remove", "find", "contains", "concat", "sort", "clone",
                 "clear", "freeze", "isfrozen", "keys", "values"}},
      {"string", {"upper", "lower", "len", "reverse", "trim", "rep", "sub", "split",
                  "find", "match", "gsub", "format", "startswith", "endswith", "replace"}},
      {"color", {"black", "white", "red", "green", "blue", "yellow", "cyan", "magenta",
                 "orange", "purple", "pink", "gray", "darkgray", "lime", "teal",
                 "gold", "silver", "navy", "new", "rgb", "hex", "paint"}},
      {"Color3", {"new", "fromRGB", "fromHSV", "fromHSL", "fromHex"}},
      {"task", {"wait", "spawn", "defer", "delay", "runFile", "cancel", "wake", "join"}},
      {"io", {"read", "richRead", "write", "richWrite", "open"}},
      {"bit32", {"band", "bor", "bxor", "bnot", "btest", "lshift", "rshift",
                 "arshift", "lrotate", "rrotate", "extract", "replace",
                 "countlz", "countrz"}},
      {"chrono", {"now", "clock", "ms", "since", "date", "format", "parts",
                  "sleep", "measure"}},
      {"json", {"encode", "decode", "tryDecode"}},
      {"fs", {"exists", "isFile", "isDir", "readText", "writeText", "richWriteText",
              "appendText", "mkdir", "remove", "rename", "copy", "listDir",
              "cwd", "join", "basename", "dirname", "ext", "abspath", "size"}},
      {"tagger", {"add", "remove", "has", "get", "getTags", "clear", "allTags",
                  "onAdded", "onRemoved"}},
      {"decay", {"after", "addItem", "cancel", "remaining", "count", "clear"}},
      {"signal", {"new"}},
      {"coroutine", {"create", "resume", "yield", "status", "wrap", "running",
                     "isyieldable", "close"}},
      {"flow", {"create", "yield", "from", "range"}},
      {"touch", {"count", "isTouching", "fingers", "enabled", "simulateWithMouse",
                 "longPressTime", "doubleTapTime", "onTouchDown", "onTouchMove",
                 "onTouchUp", "onTap", "onDoubleTap", "onLongPress", "onDrag",
                 "onPinch", "onTwoFingerDrag"}},
  };
  auto it = kMembers.find(owner);
  if (it != kMembers.end()) return it->second;
  return {"position", "rotation", "scale", "lookVector", "rightVector", "upVector",
          "color", "material", "texture", "reflectance", "transparency",
          "anchored", "mass", "massless", "materialAffectsMass", "gravityScale",
          "render", "focus", "unfocusOnHide", "visible", "velocity",
          "add", "remove", "destroy", "run", "step", "stop", "gui", "mouse", "touch", "camera", "objects", "backfaceCulling", "doubleSided", "addTag", "removeTag", "hasTag", "getTags", "richWrite", "connect", "once", "fire", "disconnect", "next", "reset", "take", "collect",
          "raycast", "intersects", "getCollisions", "isKeyDown", "wasKeyPressed",
          "wasKeyReleased", "getVisibleObjects", "isVisible", "setSkybox", "setResolution", "maximize", "restore", "maximized", "fullscreen",
          "setIcon", "playSound", "playAnimation", "emit", "clear",
          "play", "pause", "resume", "wait", "cancel", "tostring", "toint", "tofloat", "type", "len"};
}

static std::vector<std::string> collect_buffer_symbols(const std::string& src) {
  std::set<std::string> syms;
  const char* p = src.c_str();
  auto skip_ws = [&]() { while (*p == ' ' || *p == '\t') ++p; };
  auto read_id = [&]() -> std::string {
    if (!(g_ascii_isalpha(*p) || *p == '_')) return "";
    const char* s = p;
    while (g_ascii_isalnum(*p) || *p == '_') ++p;
    return std::string(s, static_cast<size_t>(p - s));
  };
  while (*p) {
    if (*p == '|') { while (*p && *p != '\n') ++p; continue; }
    if (*p == '"' || *p == '\'' || *p == '`') {
      char q = *p++;
      while (*p && *p != q) { if (*p == '\\' && p[1]) ++p; ++p; }
      if (*p == q) ++p;
      continue;
    }
    if (g_ascii_isalpha(*p) || *p == '_') {
      std::string w = read_id();
      if (w == "variable" || w == "function" || w == "fn" ||
          w == "class" || w == "struct" || w == "enum") {
        skip_ws();
        std::string nm = read_id();
        if (nm.size() >= 2) syms.insert(nm);
      }
      continue;
    }
    ++p;
  }
  return std::vector<std::string>(syms.begin(), syms.end());
}

static void update_autocomplete(IdeState* state, bool force_open) {
  if (!state || !state->active_tab || !state->ac_popover || !state->ac_list ||
      state->shutting_down || state->modal_open) {
    return;
  }
  GtkTextBuffer* buf = state->active_tab->buffer;
  GtkTextIter cur;
  gtk_text_buffer_get_iter_at_mark(buf, &cur, gtk_text_buffer_get_insert(buf));
  GtkTextIter ls = cur;
  gtk_text_iter_set_line_offset(&ls, 0);
  char* line_c = gtk_text_buffer_get_text(buf, &ls, &cur, FALSE);
  std::string before(line_c ? line_c : "");
  g_free(line_c);

  std::string trimmed_l = trim_copy(before);
  if (!trimmed_l.empty() && trimmed_l[0] == '|' &&
      (trimmed_l.size() == 1 || (trimmed_l[1] != '?' && trimmed_l[1] != '!'))) {
    hide_autocomplete(state);
    return;
  }

  gint cur_off = gtk_text_iter_get_offset(&cur);
  std::vector<AcItem> cands;

  size_t i = before.size();
  while (i > 0 && (std::isalnum(static_cast<unsigned char>(before[i - 1])) ||
                   before[i - 1] == '_')) {
    --i;
  }
  std::string prefix = before.substr(i);
  std::string prefix_low = to_lower_copy(prefix);

  if (i > 0 && before[i - 1] == '@') {
    static const char* const kTags[] = {
        "@NoNullable", "@NN", "@SCES", "@SituationalCommentErrorState",
        "@Override", "@Ovr", "@Final", "@Fin", "@Abstract", "@Abs",
        "@Static", "@Stat", "@Protected", "@Prot", "@Cache", "@Cch",
        "@Deprecated", "@Dep", "@NoAssignCancel", "@NAC",
        "@NoPrintCancel", "@NPC", "@NoSelfReturnEffect", "@NSRE", nullptr};
    std::string full_pref = "@" + prefix_low;
    for (int k = 0; kTags[k]; ++k) {
      std::string tk = kTags[k];
      if (to_lower_copy(tk).find(full_pref) == 0) {
        cands.push_back({tk, "TAG"});
      }
    }
    state->ac_replace_start = cur_off - static_cast<gint>(prefix.size()) - 1;
    state->ac_replace_end = cur_off;
  } else if (i > 0 && before[i - 1] == '.') {
    size_t j = i - 1;
    while (j > 0 && (std::isalnum(static_cast<unsigned char>(before[j - 1])) ||
                     before[j - 1] == '_')) {
      --j;
    }
    std::string owner = before.substr(j, (i - 1) - j);
    auto members = get_member_completions(owner);
    for (const auto& m : members) {
      if (prefix_low.empty() || to_lower_copy(m).find(prefix_low) == 0) {
        cands.push_back({m, "MEM"});
      }
    }
    state->ac_replace_start = cur_off - static_cast<gint>(prefix.size());
    state->ac_replace_end = cur_off;
  } else if (prefix.size() >= 2 || force_open) {
    std::set<std::string> seen;
    auto push_if = [&](const std::string& w, const char* kind) {
      if (seen.count(w)) return;
      if (w == prefix && !force_open) return;
      std::string wl = to_lower_copy(w);
      if (prefix_low.empty() || wl.find(prefix_low) == 0) {
        seen.insert(w);
        cands.push_back({w, kind});
      }
    };
    for (const auto& sym : collect_buffer_symbols(buffer_text(buf))) {
      push_if(sym, "VAR");
    }
    for (int k = 0; kOlitinKeywords[k]; ++k) push_if(kOlitinKeywords[k], "KW");
    for (int k = 0; kOlitinBuiltins[k]; ++k) push_if(kOlitinBuiltins[k], "LIB");
    state->ac_replace_start = cur_off - static_cast<gint>(prefix.size());
    state->ac_replace_end = cur_off;
  } else {
    hide_autocomplete(state);
    return;
  }

  if (cands.empty()) {
    hide_autocomplete(state);
    return;
  }
  if (cands.size() > 14) cands.resize(14);
  state->ac_items = std::move(cands);
  state->ac_selected = 0;

  GtkWidget* child = gtk_widget_get_first_child(state->ac_list);
  while (child) {
    GtkWidget* nxt = gtk_widget_get_next_sibling(child);
    gtk_list_box_remove(GTK_LIST_BOX(state->ac_list), child);
    child = nxt;
  }
  for (const auto& item : state->ac_items) {
    GtkWidget* row = gtk_list_box_row_new();
    GtkWidget* rbox = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_widget_set_margin_start(rbox, 8);
    gtk_widget_set_margin_end(rbox, 8);
    gtk_widget_set_margin_top(rbox, 3);
    gtk_widget_set_margin_bottom(rbox, 3);

    GtkWidget* badge = gtk_label_new(item.kind.c_str());
    gtk_widget_add_css_class(badge, "ac-kind");
    GtkWidget* lbl = gtk_label_new(item.label.c_str());
    gtk_widget_add_css_class(lbl, "ac-label");
    gtk_widget_set_halign(lbl, GTK_ALIGN_START);
    gtk_widget_set_hexpand(lbl, TRUE);

    gtk_box_append(GTK_BOX(rbox), badge);
    gtk_box_append(GTK_BOX(rbox), lbl);
    gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row), rbox);
    gtk_list_box_append(GTK_LIST_BOX(state->ac_list), row);
  }

  GdkRectangle loc{};
  gtk_text_view_get_iter_location(GTK_TEXT_VIEW(state->text_view), &cur, &loc);
  int wx = 0, wy = 0;
  gtk_text_view_buffer_to_window_coords(GTK_TEXT_VIEW(state->text_view),
                                        GTK_TEXT_WINDOW_WIDGET,
                                        loc.x, loc.y + loc.height, &wx, &wy);
  GdkRectangle anchor{std::max(0, wx), std::max(0, wy), 1, 1};
  gtk_popover_set_pointing_to(GTK_POPOVER(state->ac_popover), &anchor);
  state->ac_visible = true;
  if (!gtk_widget_get_visible(state->ac_popover)) {
    gtk_popover_popup(GTK_POPOVER(state->ac_popover));
  }
  ac_select_index(state, 0);
}

// ---------------------------------------------------------------------------
// Akıllı Tuşlar & Görünüm Kontrolleri
// ---------------------------------------------------------------------------

static void apply_panel_states(IdeState* state) {
  gtk_widget_set_visible(state->sidebar, state->sidebar_visible ? TRUE : FALSE);
  if (state->sidebar_visible)
    gtk_widget_add_css_class(state->rail_files_btn, "active-rail");
  else
    gtk_widget_remove_css_class(state->rail_files_btn, "active-rail");

  gtk_widget_set_visible(state->console_panel,
                         state->console_visible ? TRUE : FALSE);
  if (state->console_visible)
    gtk_widget_add_css_class(state->rail_console_btn, "active-rail");
  else
    gtk_widget_remove_css_class(state->rail_console_btn, "active-rail");

  gtk_widget_set_visible(state->minimap_frame,
                         state->minimap_visible ? TRUE : FALSE);
  if (state->minimap_visible) {
    gtk_widget_add_css_class(state->rail_minimap_btn, "active-rail");
    gtk_widget_add_css_class(state->crumb_map_btn, "active-crumb");
  } else {
    gtk_widget_remove_css_class(state->rail_minimap_btn, "active-rail");
    gtk_widget_remove_css_class(state->crumb_map_btn, "active-crumb");
  }

  gtk_text_view_set_wrap_mode(GTK_TEXT_VIEW(state->text_view),
                              state->word_wrap ? GTK_WRAP_WORD_CHAR
                                               : GTK_WRAP_NONE);
  if (state->word_wrap) {
    gtk_widget_add_css_class(state->rail_wrap_btn, "active-rail");
    gtk_widget_add_css_class(state->crumb_wrap_btn, "active-crumb");
  } else {
    gtk_widget_remove_css_class(state->rail_wrap_btn, "active-rail");
    gtk_widget_remove_css_class(state->crumb_wrap_btn, "active-crumb");
  }

  if (state->zen_mode)
    gtk_widget_add_css_class(state->rail_zen_btn, "active-rail");
  else
    gtk_widget_remove_css_class(state->rail_zen_btn, "active-rail");
}


// ---------------------------------------------------------------------------
// Canlı Hata ve Uyarı Denetleyicisi (VS Code Tarzı: Kırmızı Hata + Sarı Uyarı)
// ---------------------------------------------------------------------------

static void switch_bottom_panel(IdeState* state, bool show_problems);

static void jump_to_line_col(IdeState* state, int line_1, int col_1) {
  if (!state || !state->active_tab || !state->text_view) return;
  GtkTextBuffer* buf = state->active_tab->buffer;
  int max_l = std::max(1, gtk_text_buffer_get_line_count(buf));
  int ln = std::max(1, std::min(line_1, max_l)) - 1;
  GtkTextIter it;
  gtk_text_buffer_get_iter_at_line(buf, &it, ln);
  int line_len = gtk_text_iter_get_chars_in_line(&it);
  int col = std::max(0, std::min(col_1 - 1, std::max(0, line_len - 1)));
  gtk_text_iter_set_line_offset(&it, col);
  gtk_text_buffer_place_cursor(buf, &it);
  gtk_text_view_scroll_to_iter(GTK_TEXT_VIEW(state->text_view), &it, 0.2,
                               TRUE, 0.0, 0.5);
  gtk_widget_grab_focus(state->text_view);
}

static void apply_diagnostics_to_ui(IdeState* state, EditorTab* tab) {
  if (!state || !tab || !tab->buffer || state->shutting_down) return;

  // Merge static warnings + syntax errors (deduped)
  tab->diagnostics.clear();
  for (const auto& d : tab->syntax_diags) tab->diagnostics.push_back(d);
  for (const auto& d : tab->static_diags) tab->diagnostics.push_back(d);

  GtkTextBuffer* buf = tab->buffer;
  GtkTextIter bs, be;
  gtk_text_buffer_get_bounds(buf, &bs, &be);
  gtk_text_buffer_remove_tag_by_name(buf, "diag_error", &bs, &be);
  gtk_text_buffer_remove_tag_by_name(buf, "diag_warn", &bs, &be);
  gtk_text_buffer_remove_tag_by_name(buf, "deprecated_strike", &bs, &be);

  int total_lines = std::max(1, gtk_text_buffer_get_line_count(buf));
  for (const auto& d : tab->diagnostics) {
    int ln = std::max(1, std::min(d.line, total_lines)) - 1;
    GtkTextIter a, b;
    gtk_text_buffer_get_iter_at_line(buf, &a, ln);
    // Strip trailing newline from clickable char count
    GtkTextIter lend = a;
    if (!gtk_text_iter_ends_line(&lend)) gtk_text_iter_forward_to_line_end(&lend);
    int vis_chars = gtk_text_iter_get_line_offset(&lend);
    int sc = std::max(0, std::min(d.start_col - 1, vis_chars));
    int ec = std::max(sc + 1, std::min(d.end_col - 1, vis_chars));
    if (vis_chars == 0) {
      // Empty line: highlight start of line cleanly without crashing
      continue;
    }
    if (sc >= vis_chars) {
      sc = std::max(0, vis_chars - 1);
      ec = vis_chars;
    }
    gtk_text_buffer_get_iter_at_line_offset(buf, &a, ln, sc);
    gtk_text_buffer_get_iter_at_line_offset(buf, &b, ln, ec);
    gtk_text_buffer_apply_tag_by_name(buf, d.is_warning ? "diag_warn" : "diag_error",
                                      &a, &b);
    if (d.is_deprecated) {
      gtk_text_buffer_apply_tag_by_name(buf, "deprecated_strike", &a, &b);
    }
  }

  if (tab != state->active_tab) return;

  int err_cnt = 0, warn_cnt = 0;
  for (const auto& d : tab->diagnostics) {
    if (d.is_warning) ++warn_cnt;
    else ++err_cnt;
  }

  if (state->diag_status_label) {
    char buf_s[64];
    g_snprintf(buf_s, sizeof(buf_s), "⊗ %d   ⚠ %d", err_cnt, warn_cnt);
    gtk_label_set_text(GTK_LABEL(state->diag_status_label), buf_s);
  }
  if (state->diag_status_btn) {
    gtk_widget_remove_css_class(state->diag_status_btn, "diag-pill-err");
    gtk_widget_remove_css_class(state->diag_status_btn, "diag-pill-warn");
    if (err_cnt > 0) gtk_widget_add_css_class(state->diag_status_btn, "diag-pill-err");
    else if (warn_cnt > 0) gtk_widget_add_css_class(state->diag_status_btn, "diag-pill-warn");
  }
  if (state->problems_badge) {
    int tot = err_cnt + warn_cnt;
    std::string bstr = std::to_string(tot);
    gtk_label_set_text(GTK_LABEL(state->problems_badge), bstr.c_str());
    gtk_widget_set_visible(state->problems_badge, tot > 0 ? TRUE : FALSE);
  }

  // Rebuild Problems ListBox
  if (state->problems_list) {
    GtkWidget* ch = gtk_widget_get_first_child(state->problems_list);
    while (ch) {
      GtkWidget* nxt = gtk_widget_get_next_sibling(ch);
      gtk_list_box_remove(GTK_LIST_BOX(state->problems_list), ch);
      ch = nxt;
    }
    if (tab->diagnostics.empty()) {
      GtkWidget* row = gtk_list_box_row_new();
      gtk_list_box_row_set_selectable(GTK_LIST_BOX_ROW(row), FALSE);
      GtkWidget* lbl = gtk_label_new(
          tr(state, "✓ Bu dosyada hata veya uyarı bulunmadı.",
             "✓ No errors or warnings found in this file."));
      gtk_widget_add_css_class(lbl, "empty-hint");
      gtk_widget_set_margin_top(lbl, 16);
      gtk_widget_set_margin_bottom(lbl, 16);
      gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row), lbl);
      gtk_list_box_append(GTK_LIST_BOX(state->problems_list), row);
    } else {
      for (const auto& d : tab->diagnostics) {
        GtkWidget* row = gtk_list_box_row_new();
        GtkWidget* box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
        gtk_widget_set_margin_start(box, 10);
        gtk_widget_set_margin_end(box, 10);
        gtk_widget_set_margin_top(box, 5);
        gtk_widget_set_margin_bottom(box, 5);

        GtkWidget* sev = gtk_label_new(d.is_warning ? "⚠" : "⊗");
        gtk_widget_add_css_class(sev, d.is_warning ? "dot-warn" : "dot-err");

        GtkWidget* msg = gtk_label_new(d.message.c_str());
        gtk_widget_set_halign(msg, GTK_ALIGN_START);
        gtk_widget_set_hexpand(msg, TRUE);
        gtk_label_set_ellipsize(GTK_LABEL(msg), PANGO_ELLIPSIZE_END);
        gtk_widget_add_css_class(msg, "file-name");

        char loc_s[48];
        g_snprintf(loc_s, sizeof(loc_s), "%s %d:%d",
                   tr(state, "Satır", "Ln"), d.line, d.start_col);
        GtkWidget* loc = gtk_label_new(loc_s);
        gtk_widget_add_css_class(loc, "file-size-tag");

        gtk_box_append(GTK_BOX(box), sev);
        gtk_box_append(GTK_BOX(box), msg);
        gtk_box_append(GTK_BOX(box), loc);
        gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row), box);
        g_object_set_data(G_OBJECT(row), "diag_line", GINT_TO_POINTER(d.line));
        g_object_set_data(G_OBJECT(row), "diag_col", GINT_TO_POINTER(d.start_col));
        gtk_list_box_append(GTK_LIST_BOX(state->problems_list), row);
      }
    }
  }

  if (state->line_gutter) gtk_widget_queue_draw(state->line_gutter);
}

static void on_problem_row_activated(GtkListBox*, GtkListBoxRow* row, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (!row) return;
  int ln = GPOINTER_TO_INT(g_object_get_data(G_OBJECT(row), "diag_line"));
  int col = GPOINTER_TO_INT(g_object_get_data(G_OBJECT(row), "diag_col"));
  if (ln > 0) jump_to_line_col(state, ln, std::max(1, col));
}

static gboolean on_editor_query_tooltip(GtkWidget* widget, gint x, gint y,
                                        gboolean keyboard_mode,
                                        GtkTooltip* tooltip, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (!state || !state->active_tab || state->active_tab->diagnostics.empty()) {
    return FALSE;
  }
  GtkTextView* tv = GTK_TEXT_VIEW(widget);
  GtkTextIter iter;
  if (keyboard_mode) {
    gtk_text_buffer_get_iter_at_mark(state->active_tab->buffer, &iter,
                                     gtk_text_buffer_get_insert(state->active_tab->buffer));
  } else {
    int bx = 0, by = 0;
    gtk_text_view_window_to_buffer_coords(tv, GTK_TEXT_WINDOW_WIDGET, x, y, &bx, &by);
    if (!gtk_text_view_get_iter_at_location(tv, &iter, bx, by)) {
      gtk_text_view_get_iter_at_position(tv, &iter, nullptr, bx, by);
    }
  }
  int ln = gtk_text_iter_get_line(&iter) + 1;
  int col = gtk_text_iter_get_line_offset(&iter) + 1;

  std::string tip;
  for (const auto& d : state->active_tab->diagnostics) {
    if (d.line == ln && (col >= d.start_col - 1 && col <= d.end_col + 1)) {
      if (!tip.empty()) tip += "\n";
      tip += (d.is_warning ? "⚠ " : "⊗ ") + d.message;
    }
  }
  if (tip.empty()) {
    // Fallback: any diagnostic on the same line
    for (const auto& d : state->active_tab->diagnostics) {
      if (d.line == ln) {
        if (!tip.empty()) tip += "\n";
        tip += (d.is_warning ? "⚠ " : "⊗ ") + d.message;
      }
    }
  }
  if (tip.empty()) return FALSE;
  gtk_tooltip_set_text(tooltip, tip.c_str());
  return TRUE;
}

static std::string mask_strings_and_plain_comments(const std::string& line) {
  std::string out = line;
  char in_q = 0;
  for (size_t i = 0; i < out.size(); ++i) {
    if (in_q) {
      if (out[i] == '\\' && i + 1 < out.size()) {
        out[i] = ' ';
        out[++i] = ' ';
        continue;
      }
      if (out[i] == in_q) in_q = 0;
      out[i] = ' ';
      continue;
    }
    if (out[i] == '"' || out[i] == '\'' || out[i] == '`') {
      in_q = out[i];
      out[i] = ' ';
      continue;
    }
    if (out[i] == '|' && (i + 1 >= out.size() || (out[i + 1] != '?' && out[i + 1] != '!'))) {
      for (size_t j = i; j < out.size(); ++j) out[j] = ' ';
      break;
    }
  }
  return out;
}


enum ScanTokKind {
  STK_IDENT = 0,
  STK_NUM,
  STK_STR,
  STK_TAG,
  STK_SIT,
  STK_OP,
  STK_NL
};

struct ScanTok {
  ScanTokKind kind = STK_OP;
  std::string text;
  int line = 1;
  int col = 1;
  int end_col = 2;
};

static std::vector<ScanTok> tokenize_for_diagnostics(const std::string& src) {
  std::vector<ScanTok> toks;
  size_t i = 0, n = src.size();
  int line = 1, col = 1;

  auto advance_utf8 = [&](size_t& idx, int& c) {
    unsigned char ch = static_cast<unsigned char>(src[idx]);
    if (ch < 0x80) { ++idx; }
    else if ((ch & 0xE0) == 0xC0 && idx + 1 < n) { idx += 2; }
    else if ((ch & 0xF0) == 0xE0 && idx + 2 < n) { idx += 3; }
    else if ((ch & 0xF8) == 0xF0 && idx + 3 < n) { idx += 4; }
    else { ++idx; }
    ++c;
  };

  struct TplState { int brace_depth = 0; };
  std::vector<TplState> tpl_stack;

  auto scan_backtick_body = [&]() {
    int sline = line, scol = col;
    while (i < n) {
      if (src[i] == '\\' && i + 1 < n) {
        advance_utf8(i, col);
        if (i < n) {
          if (src[i] == '\n') { ++i; ++line; col = 1; }
          else advance_utf8(i, col);
        }
        continue;
      }
      if (src[i] == '`') {
        ++i; ++col;
        toks.push_back({STK_STR, "`...`", sline, scol, col});
        return;
      }
      if (src[i] == '{') {
        toks.push_back({STK_STR, "`...`", sline, scol, col});
        ++i; ++col;
        tpl_stack.push_back({1});
        toks.push_back({STK_OP, "(", line, col - 1, col});
        return;
      }
      if (src[i] == '\n') { ++i; ++line; col = 1; }
      else advance_utf8(i, col);
    }
    toks.push_back({STK_STR, "`...`", sline, scol, col});
  };

  while (i < n) {
    char ch = src[i];
    char nxt = (i + 1 < n) ? src[i + 1] : '\0';
    char nxt2 = (i + 2 < n) ? src[i + 2] : '\0';

    if (ch == '\r') { ++i; continue; }
    if (ch == '\n') {
      if (toks.empty() || toks.back().kind != STK_NL) {
        toks.push_back({STK_NL, "\n", line, col, col + 1});
      }
      ++i; ++line; col = 1;
      continue;
    }
    if (ch == ' ' || ch == '\t') { ++i; ++col; continue; }

    if (ch == '|') {
      if (nxt == '>') {
        i += 2; col += 2;
        while (i < n && src[i] != '<') {
          if (src[i] == '\n') { ++i; ++line; col = 1; }
          else advance_utf8(i, col);
        }
        if (i < n && src[i] == '<') { ++i; ++col; }
        continue;
      }
      if (nxt == '?' || nxt == '!') {
        int sc = col;
        std::string st = src.substr(i, 2);
        i += 2; col += 2;
        if (i < n && src[i] == '>') { st += '>'; ++i; ++col; }
        toks.push_back({STK_SIT, st, line, sc, col});
        continue;
      }
      while (i < n && src[i] != '\n') advance_utf8(i, col);
      continue;
    }

    if (!tpl_stack.empty()) {
      if (ch == '{') {
        ++tpl_stack.back().brace_depth;
      } else if (ch == '}') {
        --tpl_stack.back().brace_depth;
        if (tpl_stack.back().brace_depth == 0) {
          tpl_stack.pop_back();
          int sc = col;
          ++i; ++col;
          toks.push_back({STK_OP, ")", line, sc, col});
          scan_backtick_body();
          continue;
        }
      }
    }

    if (ch == '"' || ch == '\'') {
      int sl = line, sc = col;
      char q = ch;
      ++i; ++col;
      while (i < n && src[i] != q && src[i] != '\n') {
        if (src[i] == '\\' && i + 1 < n) {
          advance_utf8(i, col);
          if (i < n && src[i] != '\n') advance_utf8(i, col);
          continue;
        }
        advance_utf8(i, col);
      }
      if (i < n && src[i] == q) { ++i; ++col; }
      toks.push_back({STK_STR, "\"\"", sl, sc, col});
      continue;
    }
    if (ch == '`') {
      ++i; ++col;
      scan_backtick_body();
      continue;
    }

    if (ch == '@' && (std::isalpha(static_cast<unsigned char>(nxt)) || nxt == '_')) {
      int sc = col;
      size_t s = i;
      i += 2; col += 2;
      while (i < n && (std::isalnum(static_cast<unsigned char>(src[i])) || src[i] == '_')) {
        ++i; ++col;
      }
      toks.push_back({STK_TAG, src.substr(s, i - s), line, sc, col});
      continue;
    }

    if (std::isalpha(static_cast<unsigned char>(ch)) || ch == '_') {
      int sc = col;
      size_t s = i;
      ++i; ++col;
      while (i < n && (std::isalnum(static_cast<unsigned char>(src[i])) || src[i] == '_')) {
        ++i; ++col;
      }
      toks.push_back({STK_IDENT, src.substr(s, i - s), line, sc, col});
      continue;
    }

    if (std::isdigit(static_cast<unsigned char>(ch)) ||
        (ch == '.' && std::isdigit(static_cast<unsigned char>(nxt)))) {
      int sc = col;
      size_t s = i;
      if (ch == '0' && (nxt == 'x' || nxt == 'X')) {
        i += 2; col += 2;
        while (i < n && (std::isxdigit(static_cast<unsigned char>(src[i])) || src[i] == '_')) {
          ++i; ++col;
        }
      } else if (ch == '0' && (nxt == 'b' || nxt == 'B')) {
        i += 2; col += 2;
        while (i < n && (src[i] == '0' || src[i] == '1' || src[i] == '_')) {
          ++i; ++col;
        }
      } else {
        bool seen_dot = (ch == '.');
        ++i; ++col;
        while (i < n) {
          if (std::isdigit(static_cast<unsigned char>(src[i])) || src[i] == '_') {
            ++i; ++col;
          } else if (src[i] == '.' && !seen_dot && i + 1 < n &&
                     std::isdigit(static_cast<unsigned char>(src[i + 1]))) {
            seen_dot = true; ++i; ++col;
          } else {
            break;
          }
        }
        if (i < n && (src[i] == 'f' || src[i] == 'i')) {
          while (i < n && std::isalnum(static_cast<unsigned char>(src[i]))) { ++i; ++col; }
        }
      }
      toks.push_back({STK_NUM, src.substr(s, i - s), line, sc, col});
      continue;
    }

    int sc = col;
    if ((ch == '-' && nxt == '?' && nxt2 == '-') ||
        (ch == '?' && nxt == '?' && nxt2 == '=') ||
        (ch == '\\' && nxt == '/' && nxt2 == '=') ||
        (ch == '\\' && nxt == '|' && nxt2 == '=') ||
        (ch == '<' && nxt == '<' && nxt2 == '=') ||
        (ch == '>' && nxt == '>' && nxt2 == '=') ||
        (ch == '*' && nxt == '*' && nxt2 == '=') ||
        (ch == '/' && nxt == '/' && nxt2 == '=')) {
      toks.push_back({STK_OP, src.substr(i, 3), line, sc, sc + 3});
      i += 3; col += 3;
      continue;
    }
    if ((ch == '=' && (nxt == '=' || nxt == '>')) ||
        (ch == '!' && nxt == '=') ||
        (ch == '~' && nxt == '=') ||
        (ch == '<' && nxt == '=') ||
        (ch == '>' && nxt == '=') ||
        (ch == '?' && (nxt == '?' || nxt == '.' || nxt == '[')) ||
        (ch == '.' && nxt == '.') ||
        (ch == '\\' && (nxt == '/' || nxt == '|')) ||
        (ch == '<' && nxt == '<') ||
        (ch == '>' && nxt == '>') ||
        (ch == '&' && nxt == '=') ||
        (ch == '^' && nxt == '=') ||
        (ch == '*' && (nxt == '*' || nxt == '=')) ||
        (ch == '/' && (nxt == '/' || nxt == '=')) ||
        (ch == '+' && nxt == '=') ||
        (ch == '-' && (nxt == '=' || nxt == '>')) ||
        (ch == '%' && nxt == '=')) {
      toks.push_back({STK_OP, src.substr(i, 2), line, sc, sc + 2});
      i += 2; col += 2;
      continue;
    }

    std::string one(1, ch);
    advance_utf8(i, col);
    toks.push_back({STK_OP, one, line, sc, col});
  }
  return toks;
}

static bool is_olitin_reserved_or_builtin(const std::string& w) {
  static const std::set<std::string> kAll = {
      "variable", "const", "local", "global", "void",
      "true", "false", "null", "and", "or", "not", "in",
      "if", "then", "else", "elseif", "end",
      "while", "do", "for", "repeat", "until",
      "function", "fn", "delay", "try", "catch", "finally", "throw",
      "with", "as", "return", "selfReturn", "break", "continue",
      "this", "self", "super", "class", "extends", "new",
      "struct", "enum", "defer", "switch", "case", "default",
      "import", "pyimport", "from",
      "int", "integer", "float", "string", "str", "bool", "boolean", "table", "color",
      "print", "input", "richPrint", "richInput", "richFormat", "wait",
      "type", "isinstance", "tostring", "toint", "tofloat", "tobool",
      "len", "pairs", "ipairs", "range", "error", "richError",
      "warn", "richWarn", "assert", "require",
      "band", "bor", "bxor", "bnot", "lshift", "rshift",
      "io", "math", "Color3", "task", "bit32", "chrono", "json", "fs",
      "tagger", "decay", "signal", "coroutine", "flow", "Parent"
  };
  if (kAll.count(w)) return true;
  if (w.size() > 6 && w.compare(0, 6, "Parent") == 0) {
    bool all_d = true;
    for (size_t k = 6; k < w.size(); ++k) {
      if (!std::isdigit(static_cast<unsigned char>(w[k]))) { all_d = false; break; }
    }
    if (all_d) return true;
  }
  return false;
}

static bool is_known_olitin_tag(const std::string& tag_with_at) {
  static const std::set<std::string> kTags = {
      "@NoNullable", "@NN",
      "@SCES", "@SituationalCommentErrorState",
      "@Override", "@Ovr",
      "@Final", "@Fin",
      "@Abstract", "@Abs",
      "@Static", "@Stat",
      "@Protected", "@Prot",
      "@Cache", "@Cch",
      "@Deprecated", "@Dep",
      "@NoAssignCancel", "@NAC",
      "@NoPrintCancel", "@NPC",
      "@NoSelfReturnEffect", "@NSRE"
  };
  return kTags.count(tag_with_at) > 0;
}

static bool is_assign_op_diag(const std::string& op) {
  return op == "=" || op == "+=" || op == "-=" || op == "*=" ||
         op == "/=" || op == "//=" || op == "%=" || op == "**=" ||
         op == "\\/=" || op == "?""?=" || op == "&=" || op == "\\|=" ||
         op == "^=" || op == "<<=" || op == ">>=";
}

static bool is_zero_numeric_literal(const std::string& lit) {
  if (lit.empty()) return false;
  if (lit.size() >= 2 && lit[0] == '0' && (lit[1] == 'x' || lit[1] == 'X')) {
    for (size_t k = 2; k < lit.size(); ++k) {
      if (lit[k] != '0' && lit[k] != '_') return false;
    }
    return lit.size() > 2;
  }
  bool has_digit = false;
  for (size_t k = 0; k < lit.size(); ++k) {
    char c = lit[k];
    if (c == 'f' || c == 'i') break;
    if (c == '_' || c == '.') continue;
    if (c == '0') { has_digit = true; continue; }
    return false;
  }
  return has_digit;
}

static void run_semantic_diagnostics(IdeState* state, EditorTab* tab,
                                     const std::string& src) {
  auto toks = tokenize_for_diagnostics(src);
  size_t n = toks.size();
  if (n == 0) return;

  auto is_scope_mod = [](const std::string& w) {
    return w == "local" || w == "global" || w == "l" || w == "g";
  };
  auto is_const_mod = [](const std::string& w) {
    return w == "const" || w == "c";
  };
  auto is_type_tok = [](const std::string& w) {
    if (w == "int" || w == "integer" || w == "float" || w == "string" || w == "str" ||
        w == "bool" || w == "boolean" || w == "table" || w == "color" || w == "void" ||
        w == "i" || w == "f" || w == "s" || w == "b" || w == "t") return true;
    return w.size() > 1 && std::isupper(static_cast<unsigned char>(w[0]));
  };
  auto is_decl_kw = [](const std::string& w) {
    return w == "variable" || w == "v" || w == "function" || w == "fn" ||
           w == "class" || w == "struct" || w == "enum";
  };

  auto collect_param_names = [&](size_t lparen_idx, std::set<std::string>& dst,
                                 std::set<size_t>& decl_token_indices) -> size_t {
    int depth = 1;
    size_t j = lparen_idx + 1;
    std::vector<size_t> seg;
    auto flush_seg = [&]() {
      size_t eq_pos = seg.size();
      int sub = 0;
      for (size_t k = 0; k < seg.size(); ++k) {
        const auto& tk = toks[seg[k]];
        if (tk.kind == STK_OP) {
          if (tk.text == "(" || tk.text == "{" || tk.text == "[") ++sub;
          else if (tk.text == ")" || tk.text == "}" || tk.text == "]") --sub;
          else if (sub == 0 && tk.text == "=") { eq_pos = k; break; }
        }
      }
      for (size_t k = eq_pos; k > 0; --k) {
        size_t ti = seg[k - 1];
        if (toks[ti].kind == STK_IDENT) {
          dst.insert(toks[ti].text);
          for (size_t m = 0; m < k; ++m) decl_token_indices.insert(seg[m]);
          break;
        }
      }
      seg.clear();
    };
    while (j < n && depth > 0) {
      if (toks[j].kind == STK_OP) {
        if (toks[j].text == "(" || toks[j].text == "{" || toks[j].text == "[") {
          ++depth;
          seg.push_back(j);
        } else if (toks[j].text == ")" || toks[j].text == "}" || toks[j].text == "]") {
          --depth;
          if (depth == 0) {
            flush_seg();
            return j;
          }
          seg.push_back(j);
        } else if (depth == 1 && toks[j].text == ",") {
          flush_seg();
        } else {
          seg.push_back(j);
        }
      } else if (toks[j].kind != STK_NL) {
        seg.push_back(j);
      }
      ++j;
    }
    flush_seg();
    return j;
  };

  std::set<std::string> declared_syms;
  std::set<std::string> const_vars;
  std::set<size_t> skip_ident_indices;
  std::map<std::string, int> top_level_decls;
  bool has_wildcard_import = false;

  // Arrow lambda parameters `(a, b) =>` and `a =>`
  for (size_t i = 0; i < n; ++i) {
    if (toks[i].kind == STK_OP && toks[i].text == "=>") {
      size_t prev = i;
      while (prev > 0 && toks[prev - 1].kind == STK_NL) --prev;
      if (prev > 0) {
        --prev;
        if (toks[prev].kind == STK_IDENT) {
          declared_syms.insert(toks[prev].text);
          skip_ident_indices.insert(prev);
        } else if (toks[prev].kind == STK_OP && toks[prev].text == ")") {
          int d = 1;
          size_t k = prev;
          while (k > 0 && d > 0) {
            --k;
            if (toks[k].kind == STK_OP && toks[k].text == ")") ++d;
            else if (toks[k].kind == STK_OP && toks[k].text == "(") --d;
          }
          if (d == 0) collect_param_names(k, declared_syms, skip_ident_indices);
        }
      }
    }
  }

  enum CtxKind { CTX_OTHER = 0, CTX_FUNC, CTX_LOOP, CTX_SWITCH, CTX_CLASS, CTX_STRUCT, CTX_ENUM };
  struct BlockFrame {
    CtxKind kind = CTX_OTHER;
    int base_paren = 0;
    int base_brack = 0;
    int base_brace = 0;
    bool terminated = false;
    bool unreach_warned = false;
  };
  std::vector<BlockFrame> ctx_stack;
  int paren_d = 0, brack_d = 0, brace_d = 0;

  auto at_block_level = [&]() -> bool {
    int bp = ctx_stack.empty() ? 0 : ctx_stack.back().base_paren;
    int bk = ctx_stack.empty() ? 0 : ctx_stack.back().base_brack;
    int br = ctx_stack.empty() ? 0 : ctx_stack.back().base_brace;
    return paren_d == bp && brack_d == bk && brace_d == br;
  };
  auto in_table_literal = [&]() -> bool {
    int br = ctx_stack.empty() ? 0 : ctx_stack.back().base_brace;
    return brace_d > br;
  };
  auto prev_non_nl = [&](size_t idx) -> int {
    size_t k = idx;
    while (k > 0) {
      --k;
      if (toks[k].kind != STK_NL) return static_cast<int>(k);
    }
    return -1;
  };
  auto next_non_nl = [&](size_t idx) -> int {
    size_t k = idx + 1;
    while (k < n) {
      if (toks[k].kind != STK_NL) return static_cast<int>(k);
      ++k;
    }
    return -1;
  };

  auto push_diag = [&](const DiagnosticItem& d) {
    if (tab->static_diags.size() >= 120) return;  // cap to keep editor snappy on huge broken files
    for (const auto& ex : tab->static_diags) {
      if (ex.line == d.line && ex.start_col == d.start_col && ex.message == d.message) return;
    }
    tab->static_diags.push_back(d);
  };

  // PASS 1: Collect declarations, imports, loop vars, table keys, enum/struct fields
  bool at_stmt_start = true;
  for (size_t i = 0; i < n; ++i) {
    const auto& tk = toks[i];
    if (tk.kind == STK_NL) {
      if (at_block_level()) at_stmt_start = true;
      continue;
    }
    if (tk.kind == STK_OP) {
      if (tk.text == ";") { at_stmt_start = true; continue; }
      if (tk.text == "(") { ++paren_d; at_stmt_start = false; continue; }
      if (tk.text == ")") { if (paren_d > 0) --paren_d; at_stmt_start = false; continue; }
      if (tk.text == "[") { ++brack_d; at_stmt_start = false; continue; }
      if (tk.text == "]") { if (brack_d > 0) --brack_d; at_stmt_start = false; continue; }
      if (tk.text == "{") { ++brace_d; at_stmt_start = false; continue; }
      if (tk.text == "}") { if (brace_d > 0) --brace_d; at_stmt_start = false; continue; }
      if (tk.text == "=>") {
        int nx = next_non_nl(i);
        if (nx >= 0 && toks[nx].kind == STK_IDENT && toks[nx].text == "do") {
          ctx_stack.push_back({CTX_FUNC, paren_d, brack_d, brace_d, false, false});
          i = static_cast<size_t>(nx);
          at_stmt_start = true;
          continue;
        }
      }
      at_stmt_start = false;
      continue;
    }
    if (tk.kind == STK_TAG || tk.kind == STK_SIT) continue;

    if (in_table_literal() && tk.kind == STK_IDENT) {
      int nx = next_non_nl(i);
      if (nx >= 0 && toks[nx].kind == STK_OP && toks[nx].text == "=") {
        skip_ident_indices.insert(i);
        at_stmt_start = false;
        continue;
      }
    }

    if (!ctx_stack.empty() && ctx_stack.back().kind == CTX_ENUM && at_stmt_start &&
        tk.kind == STK_IDENT && tk.text != "end") {
      skip_ident_indices.insert(i);
      at_stmt_start = false;
      continue;
    }

    if (!ctx_stack.empty() && ctx_stack.back().kind == CTX_STRUCT && at_stmt_start &&
        tk.kind == STK_IDENT && tk.text != "end" && tk.text != "function" && tk.text != "fn") {
      if (is_type_tok(tk.text) && i + 1 < n && toks[i + 1].kind == STK_IDENT) {
        skip_ident_indices.insert(i);
        skip_ident_indices.insert(i + 1);
        i += 1;
        at_stmt_start = false;
        continue;
      } else {
        skip_ident_indices.insert(i);
        at_stmt_start = false;
        continue;
      }
    }

    if (tk.kind == STK_IDENT && (tk.text == "import" || tk.text == "pyimport")) {
      size_t j = i + 1;
      std::string last_mod;
      while (j < n && toks[j].kind != STK_NL && !(toks[j].kind == STK_OP && toks[j].text == ";")) {
        if (toks[j].kind == STK_IDENT && toks[j].text == "as") {
          if (j + 1 < n && toks[j + 1].kind == STK_IDENT) {
            declared_syms.insert(toks[j + 1].text);
            skip_ident_indices.insert(j + 1);
            last_mod.clear();
            j += 2;
            continue;
          }
        } else if (toks[j].kind == STK_IDENT) {
          last_mod = toks[j].text;
          skip_ident_indices.insert(j);
        } else if (toks[j].kind == STK_OP && toks[j].text == ",") {
          if (!last_mod.empty()) declared_syms.insert(last_mod);
          last_mod.clear();
        }
        ++j;
      }
      if (!last_mod.empty()) declared_syms.insert(last_mod);
      i = (j > i) ? (j - 1) : i;
      at_stmt_start = false;
      continue;
    }

    if (tk.kind == STK_IDENT && tk.text == "from") {
      size_t j = i + 1;
      while (j < n && !(toks[j].kind == STK_IDENT && toks[j].text == "import")) {
        if (toks[j].kind == STK_IDENT) skip_ident_indices.insert(j);
        ++j;
      }
      if (j < n && toks[j].kind == STK_IDENT && toks[j].text == "import") {
        ++j;
        bool in_parens = false;
        if (j < n && toks[j].kind == STK_OP && toks[j].text == "(") {
          in_parens = true;
          ++j;
        }
        std::string pending_imp;
        while (j < n) {
          if (!in_parens && (toks[j].kind == STK_NL || (toks[j].kind == STK_OP && toks[j].text == ";"))) break;
          if (in_parens && toks[j].kind == STK_OP && toks[j].text == ")") { ++j; break; }
          if (toks[j].kind == STK_OP && toks[j].text == "*") {
            has_wildcard_import = true;
          } else if (toks[j].kind == STK_IDENT && toks[j].text == "as") {
            if (j + 1 < n && toks[j + 1].kind == STK_IDENT) {
              declared_syms.insert(toks[j + 1].text);
              skip_ident_indices.insert(j + 1);
              pending_imp.clear();
              j += 2;
              continue;
            }
          } else if (toks[j].kind == STK_IDENT) {
            pending_imp = toks[j].text;
            skip_ident_indices.insert(j);
          } else if (toks[j].kind == STK_OP && toks[j].text == ",") {
            if (!pending_imp.empty()) declared_syms.insert(pending_imp);
            pending_imp.clear();
          }
          ++j;
        }
        if (!pending_imp.empty()) declared_syms.insert(pending_imp);
        i = (j > i) ? (j - 1) : i;
      }
      at_stmt_start = false;
      continue;
    }

    if (at_stmt_start && tk.kind == STK_IDENT &&
        (is_scope_mod(tk.text) || is_const_mod(tk.text) || is_type_tok(tk.text) || is_decl_kw(tk.text))) {
      std::vector<size_t> chain;
      size_t scan = i;
      bool reached_decl = false;
      bool is_const_decl = false;
      for (int step = 0; step < 5 && scan < n; ++step) {
        if (toks[scan].kind != STK_IDENT) break;
        const std::string& w = toks[scan].text;
        chain.push_back(scan);
        if (is_const_mod(w)) is_const_decl = true;
        if (is_decl_kw(w)) { reached_decl = true; break; }
        if (!(is_scope_mod(w) || is_const_mod(w) || is_type_tok(w))) break;
        ++scan;
      }
      if (reached_decl && !chain.empty()) {
        const std::string& dkw = toks[chain.back()].text;
        size_t after = chain.back() + 1;
        if (after < n && toks[after].kind == STK_IDENT) {
          for (size_t idx_c : chain) skip_ident_indices.insert(idx_c);
          skip_ident_indices.insert(after);
          std::string sym = toks[after].text;
          declared_syms.insert(sym);
          if (is_const_decl && (dkw == "variable" || dkw == "v")) {
            const_vars.insert(sym);
          }
          if (ctx_stack.empty()) {
            if (top_level_decls.count(sym)) {
              std::string msg = "'" + sym + "' " +
                                tr(state, "bu dosyada zaten tanımlanmış (satır ",
                                   "is already declared in this file (line ") +
                                std::to_string(top_level_decls[sym]) + ").";
              push_diag({toks[after].line, toks[after].col, toks[after].end_col, msg, true, false});
            } else {
              top_level_decls[sym] = toks[after].line;
            }
          }
          if (dkw == "function" || dkw == "fn") {
            ctx_stack.push_back({CTX_FUNC, paren_d, brack_d, brace_d, false, false});
            if (after + 1 < n && toks[after + 1].kind == STK_OP && toks[after + 1].text == "(") {
              i = collect_param_names(after + 1, declared_syms, skip_ident_indices);
            } else {
              i = after;
            }
            at_stmt_start = false;
            continue;
          } else if (dkw == "class") {
            ctx_stack.push_back({CTX_CLASS, paren_d, brack_d, brace_d, false, false});
            i = after;
            at_stmt_start = false;
            continue;
          } else if (dkw == "struct") {
            ctx_stack.push_back({CTX_STRUCT, paren_d, brack_d, brace_d, false, false});
            i = after;
            at_stmt_start = false;
            continue;
          } else if (dkw == "enum") {
            ctx_stack.push_back({CTX_ENUM, paren_d, brack_d, brace_d, false, false});
            i = after;
            at_stmt_start = false;
            continue;
          } else {
            i = after;
            at_stmt_start = false;
            continue;
          }
        }
      }
    }

    if (tk.kind == STK_IDENT && (tk.text == "function" || tk.text == "fn")) {
      int pr = prev_non_nl(i);
      if (!(pr >= 0 && toks[pr].kind == STK_OP && (toks[pr].text == "." || toks[pr].text == "?."))) {
        ctx_stack.push_back({CTX_FUNC, paren_d, brack_d, brace_d, false, false});
        if (i + 1 < n && toks[i + 1].kind == STK_OP && toks[i + 1].text == "(") {
          i = collect_param_names(i + 1, declared_syms, skip_ident_indices);
        }
        at_stmt_start = false;
        continue;
      }
    }

    if (tk.kind == STK_IDENT && tk.text == "for") {
      int pr = prev_non_nl(i);
      if (!(pr >= 0 && toks[pr].kind == STK_OP && (toks[pr].text == "." || toks[pr].text == "?."))) {
        ctx_stack.push_back({CTX_LOOP, paren_d, brack_d, brace_d, false, false});
        size_t j = i + 1;
        while (j < n && toks[j].kind != STK_NL) {
          if (toks[j].kind == STK_IDENT && toks[j].text == "in") break;
          if (toks[j].kind == STK_OP && toks[j].text == "=") break;
          if (toks[j].kind == STK_IDENT) {
            declared_syms.insert(toks[j].text);
            skip_ident_indices.insert(j);
          }
          ++j;
        }
        at_stmt_start = false;
        continue;
      }
    }

    if (tk.kind == STK_IDENT && tk.text == "catch") {
      if (i + 1 < n && toks[i + 1].kind == STK_IDENT && toks[i + 1].text != "end") {
        declared_syms.insert(toks[i + 1].text);
        skip_ident_indices.insert(i + 1);
      }
      at_stmt_start = false;
      continue;
    }

    if (tk.kind == STK_IDENT && tk.text == "as") {
      if (i + 1 < n && toks[i + 1].kind == STK_IDENT) {
        declared_syms.insert(toks[i + 1].text);
        skip_ident_indices.insert(i + 1);
      }
      at_stmt_start = false;
      continue;
    }

    if (tk.kind == STK_IDENT) {
      int pr = prev_non_nl(i);
      bool after_dot = (pr >= 0 && toks[pr].kind == STK_OP && (toks[pr].text == "." || toks[pr].text == "?."));
      if (!after_dot) {
        if (tk.text == "while" || tk.text == "repeat") ctx_stack.push_back({CTX_LOOP, paren_d, brack_d, brace_d, false, false});
        else if (tk.text == "switch") ctx_stack.push_back({CTX_SWITCH, paren_d, brack_d, brace_d, false, false});
        else if (tk.text == "if" || tk.text == "try" || tk.text == "with" || tk.text == "delay")
          ctx_stack.push_back({CTX_OTHER, paren_d, brack_d, brace_d, false, false});
        else if (tk.text == "end" || tk.text == "until") {
          if (!ctx_stack.empty()) ctx_stack.pop_back();
        }
      }
    }

    if (tk.kind == STK_IDENT && (tk.text == "then" || tk.text == "do")) {
      at_stmt_start = true;
    } else {
      at_stmt_start = false;
    }
  }

  // PASS 2: Semantic & Lint Validation (Errors + Warnings)
  ctx_stack.clear();
  paren_d = 0; brack_d = 0; brace_d = 0;
  int loop_depth = 0, switch_depth = 0;

  auto push_ctx = [&](CtxKind c) {
    ctx_stack.push_back({c, paren_d, brack_d, brace_d, false, false});
    if (c == CTX_LOOP) ++loop_depth;
    else if (c == CTX_SWITCH) ++switch_depth;
  };
  auto pop_ctx = [&]() {
    if (ctx_stack.empty()) return;
    CtxKind c = ctx_stack.back().kind;
    ctx_stack.pop_back();
    if (c == CTX_LOOP && loop_depth > 0) --loop_depth;
    else if (c == CTX_SWITCH && switch_depth > 0) --switch_depth;
  };

  bool stmt_start = true;
  for (size_t i = 0; i < n; ++i) {
    const auto& tk = toks[i];

    if (tk.kind == STK_NL) {
      if (at_block_level()) stmt_start = true;
      continue;
    }

    if (tk.kind == STK_TAG) {
      if (!is_known_olitin_tag(tk.text)) {
        std::string msg = std::string(tr(state, "Bilinmeyen @Tag dekoratörü: '",
                                         "Unknown @Tag decorator: '")) +
                          tk.text + "'.";
        push_diag({tk.line, tk.col, tk.end_col, msg, false, false});
      }
      continue;
    }

    if (tk.kind == STK_SIT) continue;

    if (tk.kind == STK_IDENT) {
      int pr = prev_non_nl(i);
      bool after_dot = (pr >= 0 && toks[pr].kind == STK_OP && (toks[pr].text == "." || toks[pr].text == "?."));
      if (!after_dot && (tk.text == "else" || tk.text == "elseif" || tk.text == "catch" ||
                         tk.text == "finally" || tk.text == "case" || tk.text == "default")) {
        if (!ctx_stack.empty()) {
          ctx_stack.back().terminated = false;
          ctx_stack.back().unreach_warned = false;
        }
        stmt_start = (tk.text == "else" || tk.text == "finally" || tk.text == "default");
        continue;
      }
      if (!after_dot && (tk.text == "end" || tk.text == "until")) {
        pop_ctx();
        stmt_start = false;
        continue;
      }
    }

    if (stmt_start && at_block_level() && !ctx_stack.empty()) {
      if (ctx_stack.back().terminated && !ctx_stack.back().unreach_warned) {
        ctx_stack.back().unreach_warned = true;
        push_diag({tk.line, tk.col, tk.end_col,
                   tr(state, "Erişilemeyen kod (önceki return/break/continue/throw sonrası).",
                      "Unreachable code after return/break/continue/throw."),
                   true, false});
      }
    }

    if (tk.kind == STK_OP) {
      if (tk.text == ";") { stmt_start = true; continue; }
      if (tk.text == "(") { ++paren_d; stmt_start = false; continue; }
      if (tk.text == ")") { if (paren_d > 0) --paren_d; stmt_start = false; continue; }
      if (tk.text == "[") { ++brack_d; stmt_start = false; continue; }
      if (tk.text == "]") { if (brack_d > 0) --brack_d; stmt_start = false; continue; }
      if (tk.text == "{") { ++brace_d; stmt_start = false; continue; }
      if (tk.text == "}") { if (brace_d > 0) --brace_d; stmt_start = false; continue; }

      if (tk.text == "=>") {
        int nx = next_non_nl(i);
        if (nx >= 0 && toks[nx].kind == STK_IDENT && toks[nx].text == "do") {
          push_ctx(CTX_FUNC);
          i = static_cast<size_t>(nx);
          stmt_start = true;
          continue;
        }
      }

      if ((tk.text == "/" || tk.text == "//" || tk.text == "%") &&
          i + 1 < n && toks[i + 1].kind == STK_NUM && is_zero_numeric_literal(toks[i + 1].text)) {
        push_diag({toks[i + 1].line, tk.col, toks[i + 1].end_col,
                   tr(state, "Sıfıra bölme hatası.", "Division by zero."),
                   false, false});
      }

      stmt_start = false;
      continue;
    }

    if (stmt_start && at_block_level() && (tk.kind == STK_NUM || tk.kind == STK_STR)) {
      bool ends_here = (i + 1 >= n || toks[i + 1].kind == STK_NL ||
                        (toks[i + 1].kind == STK_OP && toks[i + 1].text == ";"));
      if (ends_here) {
        push_diag({tk.line, tk.col, tk.end_col,
                   tr(state, "Etkisiz ifade: bu değer kullanılmıyor.",
                      "Statement has no effect: value is unused."),
                   true, false});
      }
      stmt_start = false;
      continue;
    }

    if (tk.kind == STK_IDENT) {
      int pr = prev_non_nl(i);
      bool after_dot = (pr >= 0 && toks[pr].kind == STK_OP && (toks[pr].text == "." || toks[pr].text == "?."));
      bool after_hash = (pr >= 0 && toks[pr].kind == STK_OP && toks[pr].text == "#");

      if (!after_dot && !after_hash) {
        if (tk.text == "function" || tk.text == "fn") push_ctx(CTX_FUNC);
        else if (tk.text == "for" || tk.text == "while" || tk.text == "repeat") push_ctx(CTX_LOOP);
        else if (tk.text == "switch") push_ctx(CTX_SWITCH);
        else if (tk.text == "class") push_ctx(CTX_CLASS);
        else if (tk.text == "struct") push_ctx(CTX_STRUCT);
        else if (tk.text == "enum") push_ctx(CTX_ENUM);
        else if (tk.text == "if" || tk.text == "try" || tk.text == "with" || tk.text == "delay")
          push_ctx(CTX_OTHER);

        if (tk.text == "break") {
          if (loop_depth == 0 && switch_depth == 0) {
            push_diag({tk.line, tk.col, tk.end_col,
                       tr(state, "'break' yalnızca bir döngü veya switch içinde kullanılabilir.",
                          "'break' can only be used inside a loop or switch."),
                       false, false});
          }
          if (stmt_start && !ctx_stack.empty()) ctx_stack.back().terminated = true;
        } else if (tk.text == "continue") {
          if (loop_depth == 0) {
            push_diag({tk.line, tk.col, tk.end_col,
                       tr(state, "'continue' yalnızca bir döngü içinde kullanılabilir.",
                          "'continue' can only be used inside a loop."),
                       false, false});
          }
          if (stmt_start && !ctx_stack.empty()) ctx_stack.back().terminated = true;
        } else if (tk.text == "return" || tk.text == "selfReturn") {
          // Olitin allows `return` (exit chunk/function) and `selfReturn` (exit block & pass value) anywhere
          if (stmt_start && !ctx_stack.empty()) ctx_stack.back().terminated = true;
        } else if (tk.text == "throw") {
          if (stmt_start && !ctx_stack.empty()) ctx_stack.back().terminated = true;
        }

        bool is_decl_pos = (skip_ident_indices.count(i) > 0);
        if (!is_decl_pos && !is_olitin_reserved_or_builtin(tk.text) &&
            !declared_syms.count(tk.text) && !has_wildcard_import) {
          std::string msg = std::string(tr(state, "Tanımsız değişken veya sembol: '",
                                           "Undefined variable or symbol: '")) +
                            tk.text + "'.";
          push_diag({tk.line, tk.col, tk.end_col, msg, false, false});
        } else if (!is_decl_pos && const_vars.count(tk.text)) {
          if (i + 1 < n && toks[i + 1].kind == STK_OP && is_assign_op_diag(toks[i + 1].text)) {
            std::string msg = std::string(tr(state, "Sabit (const) değişkene tekrar atama yapılamaz: '",
                                             "Cannot reassign const variable: '")) +
                              tk.text + "'.";
            push_diag({tk.line, tk.col, tk.end_col, msg, false, false});
          }
        } else if (!is_decl_pos && stmt_start && at_block_level() &&
                   !is_olitin_reserved_or_builtin(tk.text)) {
          bool ends_here = (i + 1 >= n || toks[i + 1].kind == STK_NL ||
                            (toks[i + 1].kind == STK_OP && toks[i + 1].text == ";"));
          if (ends_here) {
            std::string msg = std::string(tr(state, "Etkisiz ifade: '", "Statement has no effect: '")) +
                              tk.text + tr(state, "' sonucu kullanılmıyor.", "' is unused.");
            push_diag({tk.line, tk.col, tk.end_col, msg, true, false});
          }
        }

        if (i + 2 < n && toks[i + 1].kind == STK_OP &&
            (toks[i + 1].text == "==" || toks[i + 1].text == "!=" || toks[i + 1].text == "~=") &&
            toks[i + 2].kind == STK_IDENT && toks[i + 2].text == tk.text) {
          bool rhs_has_dot_or_call = (i + 3 < n && toks[i + 3].kind == STK_OP &&
                                      (toks[i + 3].text == "." || toks[i + 3].text == "(" || toks[i + 3].text == "["));
          if (!rhs_has_dot_or_call) {
            std::string msg = std::string(tr(state, "Kendisiyle karşılaştırma: '", "Self-comparison: '")) +
                              tk.text + " " + toks[i + 1].text + " " + tk.text + "'.";
            push_diag({tk.line, tk.col, toks[i + 2].end_col, msg, true, false});
          }
        }
      }

      if (!after_dot && (tk.text == "then" || tk.text == "do")) {
        stmt_start = true;
      } else {
        stmt_start = false;
      }
      continue;
    }

    stmt_start = false;
  }
}

static void scan_static_diagnostics(IdeState* state, EditorTab* tab) {
  if (!state || !tab || !tab->buffer) return;
  tab->static_diags.clear();
  if (!state->live_diagnostics) return;

  std::string src = buffer_text(tab->buffer);
  std::vector<std::string> lines;
  size_t pos = 0;
  while (pos <= src.size()) {
    size_t nl = src.find('\n', pos);
    if (nl == std::string::npos) {
      lines.push_back(src.substr(pos));
      break;
    }
    lines.push_back(src.substr(pos, nl - pos));
    pos = nl + 1;
  }

  auto has_situational_marker = [](const std::string& s) -> bool {
    for (size_t i = 0; i + 1 < s.size(); ++i) {
      if (s[i] == '|' && (s[i + 1] == '?' || s[i + 1] == '!')) return true;
    }
    return false;
  };

  auto extract_first_word = [](const std::string& s) -> std::string {
    size_t i = 0;
    while (i < s.size() && std::isspace(static_cast<unsigned char>(s[i]))) ++i;
    size_t j = i;
    while (j < s.size() && (std::isalnum(static_cast<unsigned char>(s[j])) || s[j] == '_')) ++j;
    return s.substr(i, j - i);
  };

  auto find_tag_token = [](const std::string& line, const std::vector<std::string>& names,
                           size_t& out_pos, size_t& out_len, std::string& out_name) -> bool {
    for (size_t i = 0; i < line.size(); ++i) {
      if (line[i] != '@') continue;
      size_t j = i + 1;
      while (j < line.size() && (std::isalnum(static_cast<unsigned char>(line[j])) || line[j] == '_')) ++j;
      std::string nm = line.substr(i + 1, j - (i + 1));
      for (const auto& target : names) {
        if (nm == target) {
          size_t end_p = j;
          if (end_p < line.size() && line[end_p] == '(') {
            size_t cl = line.find(')', end_p);
            if (cl != std::string::npos) end_p = cl + 1;
          }
          out_pos = i;
          out_len = end_p - i;
          out_name = nm;
          return true;
        }
      }
    }
    return false;
  };

  bool has_pending_sces = false;
  int sces_line = 0, sces_col = 1, sces_end = 2;
  bool has_pending_dep = false;
  std::string pending_dep_reason;
  std::map<std::string, std::string> deprecated_symbols;
  std::vector<int> block_stack;  // 1 = class/struct, 0 = other
  int type_depth = 0;

  for (size_t li = 0; li < lines.size(); ++li) {
    std::string masked = mask_strings_and_plain_comments(lines[li]);
    std::string trimmed = trim_copy(masked);
    if (trimmed.empty()) continue;

    // Track class/struct vs generic block depth
    std::string w0 = extract_first_word(trimmed);
    bool opens_type = false;
    {
      // Check `class Name` or `local class Name` / `struct Name`
      std::vector<std::string> ws;
      size_t p = 0;
      while (p < trimmed.size() && ws.size() < 4) {
        while (p < trimmed.size() && std::isspace(static_cast<unsigned char>(trimmed[p]))) ++p;
        size_t s = p;
        while (p < trimmed.size() && (std::isalnum(static_cast<unsigned char>(trimmed[p])) || trimmed[p] == '_')) ++p;
        if (p > s) ws.push_back(trimmed.substr(s, p - s));
        else break;
      }
      for (const auto& tok : ws) {
        if (tok == "class" || tok == "struct") { opens_type = true; break; }
      }
    }
    if (opens_type) {
      block_stack.push_back(1);
      ++type_depth;
    } else if (w0 == "end" || w0 == "until") {
      if (!block_stack.empty()) {
        if (block_stack.back() == 1 && type_depth > 0) --type_depth;
        block_stack.pop_back();
      }
    } else if (w0 == "if" || w0 == "while" || w0 == "for" || w0 == "repeat" ||
               w0 == "switch" || w0 == "try" || w0 == "with" ||
               w0 == "function" || w0 == "fn") {
      if (masked.find(" end") == std::string::npos) {
        block_stack.push_back(0);
      }
    }

    // 1. Misplaced class-only tags outside class/struct
    size_t tp = 0, tl = 0;
    std::string tname;
    if (type_depth == 0 &&
        find_tag_token(masked, {"Override", "Ovr", "Static", "Stat", "Protected", "Prot"},
                       tp, tl, tname)) {
      std::string msg = is_en(state)
                            ? ("@" + tname + " can only be used inside a class or struct.")
                            : ("@" + tname + " yalnızca bir class veya struct içinde kullanılabilir.");
      tab->static_diags.push_back(
          {static_cast<int>(li) + 1, static_cast<int>(tp) + 1,
           static_cast<int>(tp + tl) + 1, msg, true, false});
    }

    // 2. Unused @SCES / @SituationalCommentErrorState
    if (find_tag_token(masked, {"SCES", "SituationalCommentErrorState"}, tp, tl, tname)) {
      std::string after = trim_copy(masked.substr(tp + tl));
      if (!after.empty()) {
        if (!has_situational_marker(after)) {
          tab->static_diags.push_back(
              {static_cast<int>(li) + 1, static_cast<int>(tp) + 1,
               static_cast<int>(tp + tl) + 1,
               tr(state,
                  "Kullanılmayan @SCES: bu satırda durumsal yorum (|? / |!) bulunamadı.",
                  "Unused @SCES: no situational comment (|? / |!) found on this statement."),
               true, false});
        }
      } else {
        has_pending_sces = true;
        sces_line = static_cast<int>(li) + 1;
        sces_col = static_cast<int>(tp) + 1;
        sces_end = static_cast<int>(tp + tl) + 1;
      }
    } else if (has_pending_sces) {
      bool is_another_tag = (!trimmed.empty() && trimmed[0] == '@');
      if (!is_another_tag) {
        if (!has_situational_marker(masked)) {
          tab->static_diags.push_back(
              {sces_line, sces_col, sces_end,
               tr(state,
                  "Kullanılmayan @SCES: sonraki satırda durumsal yorum (|? / |!) bulunamadı.",
                  "Unused @SCES: no situational comment (|? / |!) found on the following statement."),
               true, false});
        }
        has_pending_sces = false;
      }
    }

    // 3. @Deprecated / @Dep tracking
    if (find_tag_token(masked, {"Deprecated", "Dep"}, tp, tl, tname)) {
      has_pending_dep = true;
      pending_dep_reason.clear();
      // Extract optional reason string from original line
      size_t q1 = lines[li].find('"', tp);
      if (q1 != std::string::npos) {
        size_t q2 = lines[li].find('"', q1 + 1);
        if (q2 != std::string::npos) pending_dep_reason = lines[li].substr(q1 + 1, q2 - q1 - 1);
      }
    } else if (has_pending_dep && (!trimmed.empty() && trimmed[0] != '@')) {
      // Find declared symbol name after function/fn/class/struct/enum/variable/v
      std::vector<std::string> ws;
      size_t p = 0;
      while (p < masked.size() && ws.size() < 6) {
        while (p < masked.size() && std::isspace(static_cast<unsigned char>(masked[p]))) ++p;
        size_t s = p;
        while (p < masked.size() && (std::isalnum(static_cast<unsigned char>(masked[p])) || masked[p] == '_')) ++p;
        if (p > s) ws.push_back(masked.substr(s, p - s));
        else break;
      }
      for (size_t k = 0; k + 1 < ws.size(); ++k) {
        if (ws[k] == "function" || ws[k] == "fn" || ws[k] == "class" ||
            ws[k] == "struct" || ws[k] == "enum" || ws[k] == "variable" || ws[k] == "v") {
          deprecated_symbols[ws[k + 1]] = pending_dep_reason;
          size_t npos = masked.find(ws[k + 1]);
          if (npos != std::string::npos) {
            std::string msg = "'" + ws[k + 1] + "' " +
                              tr(state, "kullanımdan kaldırıldı (@Deprecated)", "is deprecated (@Deprecated)");
            if (!pending_dep_reason.empty()) msg += ": " + pending_dep_reason;
            tab->static_diags.push_back(
                {static_cast<int>(li) + 1, static_cast<int>(npos) + 1,
                 static_cast<int>(npos + ws[k + 1].size()) + 1, msg, true, true});
          }
          break;
        }
      }
      has_pending_dep = false;
    }
  }

  // @SCES sitting alone at EOF (just like `@SCES` on line 1!)
  if (has_pending_sces) {
    tab->static_diags.push_back(
        {sces_line, sces_col, sces_end,
         tr(state,
            "Kullanılmayan @SCES: ardından durumsal yorum (|? / |!) içeren bir ifade gelmiyor.",
            "Unused @SCES: not followed by a statement containing a situational comment (|? / |!)."),
         true, false});
  }

  // Flag usages of @Deprecated symbols across the file
  if (!deprecated_symbols.empty()) {
    for (size_t li = 0; li < lines.size(); ++li) {
      std::string masked = mask_strings_and_plain_comments(lines[li]);
      for (const auto& kv : deprecated_symbols) {
        const std::string& sym = kv.first;
        size_t pos_s = 0;
        while ((pos_s = masked.find(sym, pos_s)) != std::string::npos) {
          bool left_ok = (pos_s == 0) || !(std::isalnum(static_cast<unsigned char>(masked[pos_s - 1])) || masked[pos_s - 1] == '_');
          bool right_ok = (pos_s + sym.size() >= masked.size()) || !(std::isalnum(static_cast<unsigned char>(masked[pos_s + sym.size()])) || masked[pos_s + sym.size()] == '_');
          if (left_ok && right_ok) {
            bool already = false;
            for (const auto& ex : tab->static_diags) {
              if (ex.line == static_cast<int>(li) + 1 && ex.start_col == static_cast<int>(pos_s) + 1) {
                already = true; break;
              }
            }
            if (!already) {
              std::string msg = "'" + sym + "' " +
                                tr(state, "kullanımdan kaldırıldı (@Deprecated)", "is deprecated (@Deprecated)");
              if (!kv.second.empty()) msg += ": " + kv.second;
              tab->static_diags.push_back(
                  {static_cast<int>(li) + 1, static_cast<int>(pos_s) + 1,
                   static_cast<int>(pos_s + sym.size()) + 1, msg, true, true});
            }
          }
          pos_s += sym.size();
        }
      }
    }
  }

  // Run full 2-pass semantic & lint analyzer (undefined symbols, const reassignment, unknown @Tags, etc.)
  run_semantic_diagnostics(state, tab, src);
}

// Parse JSON from `olitin check --stdin --json`
static std::vector<DiagnosticItem> parse_olitin_check_json(const std::string& json) {
  std::vector<DiagnosticItem> out;
  if (json.find("\"ok\": true") != std::string::npos) return out;
  size_t pos = json.find("\"diagnostics\"");
  if (pos == std::string::npos) return out;

  auto read_int = [&](const std::string& obj, const char* key, int def_v) -> int {
    std::string k = std::string("\"") + key + "\"";
    size_t p = obj.find(k);
    if (p == std::string::npos) return def_v;
    p = obj.find(':', p + k.size());
    if (p == std::string::npos) return def_v;
    ++p;
    while (p < obj.size() && std::isspace(static_cast<unsigned char>(obj[p]))) ++p;
    return std::atoi(obj.c_str() + p);
  };
  auto read_str = [&](const std::string& obj, const char* key) -> std::string {
    std::string k = std::string("\"") + key + "\"";
    size_t p = obj.find(k);
    if (p == std::string::npos) return "";
    p = obj.find(':', p + k.size());
    if (p == std::string::npos) return "";
    p = obj.find('"', p + 1);
    if (p == std::string::npos) return "";
    ++p;
    std::string res;
    while (p < obj.size() && obj[p] != '"') {
      if (obj[p] == '\\' && p + 1 < obj.size()) {
        ++p;
        if (obj[p] == 'n') res += '\n';
        else if (obj[p] == 't') res += '\t';
        else res += obj[p];
      } else {
        res += obj[p];
      }
      ++p;
    }
    return res;
  };

  size_t cur = pos;
  while ((cur = json.find('{', cur)) != std::string::npos) {
    size_t end_b = json.find('}', cur);
    if (end_b == std::string::npos) break;
    std::string obj = json.substr(cur, end_b - cur + 1);
    cur = end_b + 1;
    std::string msg = read_str(obj, "message");
    if (msg.empty()) continue;
    int ln = std::max(1, read_int(obj, "line", 1));
    int sc = std::max(1, read_int(obj, "column", 1));
    int ec = std::max(sc + 1, read_int(obj, "endColumn", sc + 1));
    std::string sev = read_str(obj, "severity");
    out.push_back({ln, sc, ec, msg, sev == "warning", false});
  }
  return out;
}

struct DiagJobArgs {
  IdeState* state = nullptr;
  EditorTab* tab = nullptr;
  uint64_t gen = 0;
  std::string source;
  std::string import_path;
  std::string py_exe;
  std::string cli_cmd;
};

struct DiagJobResult {
  IdeState* state = nullptr;
  EditorTab* tab = nullptr;
  uint64_t gen = 0;
  std::vector<DiagnosticItem> syntax_diags;
};

static gboolean diag_result_idle(gpointer data) {
  DiagJobResult* res = static_cast<DiagJobResult*>(data);
  IdeState* state = res->state;
  if (state && !state->shutting_down) {
    auto it = std::find(state->tabs.begin(), state->tabs.end(), res->tab);
    if (it != state->tabs.end() && res->tab->diag_generation == res->gen) {
      res->tab->syntax_diags = std::move(res->syntax_diags);
      apply_diagnostics_to_ui(state, res->tab);
    }
  }
  delete res;
  return G_SOURCE_REMOVE;
}

static gpointer diag_worker_thread(gpointer data) {
  DiagJobArgs* job = static_cast<DiagJobArgs*>(data);
  std::string stdout_str;

#ifdef _WIN32
  SECURITY_ATTRIBUTES sa{};
  sa.nLength = sizeof(sa);
  sa.bInheritHandle = TRUE;
  HANDLE in_r = nullptr, in_w = nullptr, out_r = nullptr, out_w = nullptr;
  if (CreatePipe(&in_r, &in_w, &sa, 0) && CreatePipe(&out_r, &out_w, &sa, 0)) {
    SetHandleInformation(in_w, HANDLE_FLAG_INHERIT, 0);
    SetHandleInformation(out_r, HANDLE_FLAG_INHERIT, 0);

    std::vector<std::string> argv_cmd;
    std::map<std::string, std::string> env_ov;
    env_ov["PYTHONUTF8"] = "1";
    env_ov["PYTHONIOENCODING"] = "utf-8";
    if (!job->import_path.empty()) {
      const char* existing_pp = g_getenv("PYTHONPATH");
      std::string pp = job->import_path;
      if (existing_pp && *existing_pp) { pp += G_SEARCHPATH_SEPARATOR; pp += existing_pp; }
      env_ov["PYTHONPATH"] = pp;
      argv_cmd = {job->py_exe, "-m", "olitin", "check", "--stdin", "--json"};
    } else {
      argv_cmd = {job->cli_cmd, "check", "--stdin", "--json"};
    }

    std::wstring cmdline;
    for (size_t i = 0; i < argv_cmd.size(); ++i) {
      if (i > 0) cmdline += L" ";
      cmdline += quote_win_arg(utf8_to_wide(argv_cmd[i]));
    }
    std::vector<wchar_t> cmd_buf(cmdline.begin(), cmdline.end());
    cmd_buf.push_back(L'\0');
    std::vector<wchar_t> env_block = build_win_env_block(env_ov);

    STARTUPINFOW si{};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdInput = in_r;
    si.hStdOutput = out_w;
    si.hStdError = out_w;

    PROCESS_INFORMATION pi{};
    BOOL ok = CreateProcessW(nullptr, cmd_buf.data(), nullptr, nullptr, TRUE,
                             CREATE_NO_WINDOW | CREATE_UNICODE_ENVIRONMENT,
                             env_block.data(), nullptr, &si, &pi);
    CloseHandle(in_r);
    CloseHandle(out_w);
    if (ok) {
      DWORD written = 0;
      if (!job->source.empty()) {
        WriteFile(in_w, job->source.data(), static_cast<DWORD>(job->source.size()), &written, nullptr);
      }
      CloseHandle(in_w);
      char buf[1024];
      DWORD nread = 0;
      while (ReadFile(out_r, buf, sizeof(buf), &nread, nullptr) && nread > 0) {
        stdout_str.append(buf, nread);
      }
      WaitForSingleObject(pi.hProcess, 3000);
      CloseHandle(pi.hThread);
      CloseHandle(pi.hProcess);
    } else {
      CloseHandle(in_w);
    }
    CloseHandle(out_r);
  } else {
    if (in_r) CloseHandle(in_r);
    if (in_w) CloseHandle(in_w);
    if (out_r) CloseHandle(out_r);
    if (out_w) CloseHandle(out_w);
  }
#else
  GSubprocessLauncher* launcher = g_subprocess_launcher_new(
      static_cast<GSubprocessFlags>(G_SUBPROCESS_FLAGS_STDIN_PIPE |
                                     G_SUBPROCESS_FLAGS_STDOUT_PIPE |
                                     G_SUBPROCESS_FLAGS_STDERR_MERGE));
  g_subprocess_launcher_setenv(launcher, "PYTHONUTF8", "1", TRUE);
  GError* err = nullptr;
  GSubprocess* proc = nullptr;
  if (!job->import_path.empty()) {
    const char* existing_pp = g_getenv("PYTHONPATH");
    std::string pp = job->import_path;
    if (existing_pp && *existing_pp) { pp += G_SEARCHPATH_SEPARATOR; pp += existing_pp; }
    g_subprocess_launcher_setenv(launcher, "PYTHONPATH", pp.c_str(), TRUE);
    proc = g_subprocess_launcher_spawn(launcher, &err, job->py_exe.c_str(),
                                       "-m", "olitin", "check", "--stdin", "--json", nullptr);
  } else {
    proc = g_subprocess_launcher_spawn(launcher, &err, job->cli_cmd.c_str(),
                                       "check", "--stdin", "--json", nullptr);
  }
  g_object_unref(launcher);
  g_clear_error(&err);
  if (proc) {
    char* out_c = nullptr;
    if (g_subprocess_communicate_utf8(proc, job->source.c_str(), nullptr,
                                      &out_c, nullptr, &err) && out_c) {
      stdout_str = out_c;
      g_free(out_c);
    }
    g_clear_error(&err);
    g_object_unref(proc);
  }
#endif

  auto parsed = parse_olitin_check_json(stdout_str);
  g_idle_add(diag_result_idle,
             new DiagJobResult{job->state, job->tab, job->gen, std::move(parsed)});
  delete job;
  return nullptr;
}

static gboolean run_diagnostics_timeout_cb(gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  state->diag_timer_id = 0;
  if (!state || state->shutting_down || !state->active_tab) return G_SOURCE_REMOVE;
  EditorTab* tab = state->active_tab;
  if (!state->live_diagnostics) {
    tab->static_diags.clear();
    tab->syntax_diags.clear();
    apply_diagnostics_to_ui(state, tab);
    return G_SOURCE_REMOVE;
  }

  // Only check Olitin files (or untitled buffers)
  const char* dn = tab->display_name ? tab->display_name : "";
  if (*dn && !g_str_has_suffix(dn, ".oli") && !g_str_has_suffix(dn, ".olitin")) {
    tab->static_diags.clear();
    tab->syntax_diags.clear();
    apply_diagnostics_to_ui(state, tab);
    return G_SOURCE_REMOVE;
  }

  // 1. Instant static warnings (@SCES, @Override, @Deprecated)
  scan_static_diagnostics(state, tab);
  apply_diagnostics_to_ui(state, tab);

  // 2. Async syntax check (`olitin check --stdin --json`)
  char* imp = state->project_folder ? find_olitin_import_path(state->project_folder) : nullptr;
  if (!imp) {
    std::string ed = get_executable_dir();
    if (!ed.empty()) imp = find_olitin_import_path(ed.c_str());
  }
  if (!imp) {
    char* rp = g_build_filename(g_get_user_data_dir(), "olitin-studio", "runtime", "olitin", nullptr);
    imp = find_olitin_import_path(rp);
    g_free(rp);
  }

  std::string imp_s(imp ? imp : "");
  std::string py_exe = imp ? find_python_executable(imp) : "";
  std::string cli_cmd;
  if (!imp) {
    char* sys_oli = g_find_program_in_path("olitin");
    if (!sys_oli) {
      g_free(imp);
      return G_SOURCE_REMOVE;
    }
    cli_cmd = sys_oli;
    g_free(sys_oli);
  }
  g_free(imp);

  ++tab->diag_generation;
  DiagJobArgs* job = new DiagJobArgs{
      state, tab, tab->diag_generation, buffer_text(tab->buffer),
      std::move(imp_s), std::move(py_exe), std::move(cli_cmd)};
  g_thread_unref(g_thread_new("olitin-diag", diag_worker_thread, job));
  return G_SOURCE_REMOVE;
}

static void schedule_diagnostics(IdeState* state, bool immediate) {
  if (!state || state->shutting_down) return;
  if (state->diag_timer_id) {
    g_source_remove(state->diag_timer_id);
    state->diag_timer_id = 0;
  }
  if (!state->live_diagnostics) {
    if (state->active_tab) {
      state->active_tab->static_diags.clear();
      state->active_tab->syntax_diags.clear();
      apply_diagnostics_to_ui(state, state->active_tab);
    }
    return;
  }
  if (state->active_tab) {
    // Update instant static warnings right away so @SCES squiggles immediately!
    scan_static_diagnostics(state, state->active_tab);
    apply_diagnostics_to_ui(state, state->active_tab);
  }
  state->diag_timer_id = g_timeout_add(immediate ? 40 : 260,
                                       run_diagnostics_timeout_cb, state);
}

static void switch_bottom_panel(IdeState* state, bool show_problems) {
  if (!state) return;
  state->showing_problems = show_problems;
  if (!state->console_visible) {
    state->console_visible = true;
    apply_panel_states(state);
  }
  if (state->console_stack) {
    gtk_stack_set_visible_child_name(GTK_STACK(state->console_stack),
                                     show_problems ? "problems" : "terminal");
  }
  if (state->console_tab_btn && state->problems_tab_btn) {
    if (show_problems) {
      gtk_widget_remove_css_class(state->console_tab_btn, "active-crumb");
      gtk_widget_add_css_class(state->problems_tab_btn, "active-crumb");
    } else {
      gtk_widget_add_css_class(state->console_tab_btn, "active-crumb");
      gtk_widget_remove_css_class(state->problems_tab_btn, "active-crumb");
    }
  }
}


// ---------------------------------------------------------------------------
// Dil Güncelleme (Türkçe / English) & Ayarlar Penceresi (Ctrl + ,)
// ---------------------------------------------------------------------------

static void set_action_btn_label(GtkWidget* btn, const char* new_text) {
  if (!btn || !new_text) return;
  GtkWidget* box = gtk_button_get_child(GTK_BUTTON(btn));
  if (!box) return;
  GtkWidget* ch = gtk_widget_get_first_child(box);
  while (ch) {
    if (GTK_IS_LABEL(ch)) {
      gtk_label_set_text(GTK_LABEL(ch), new_text);
      return;
    }
    ch = gtk_widget_get_next_sibling(ch);
  }
}

static void apply_language_ui(IdeState* state) {
  if (!state) return;
  set_action_btn_label(state->hdr_new_btn, tr(state, "Yeni", "New"));
  gtk_widget_set_tooltip_text(state->hdr_new_btn, tr(state, "Yeni dosya (Ctrl+N)", "New file (Ctrl+N)"));
  set_action_btn_label(state->hdr_open_btn, tr(state, "Aç", "Open"));
  gtk_widget_set_tooltip_text(state->hdr_open_btn, tr(state, "Dosya aç (Ctrl+O)", "Open file (Ctrl+O)"));
  set_action_btn_label(state->hdr_save_btn, tr(state, "Kaydet", "Save"));
  gtk_widget_set_tooltip_text(state->hdr_save_btn, tr(state, "Kaydet (Ctrl+S)", "Save (Ctrl+S)"));
  set_action_btn_label(state->hdr_folder_btn, tr(state, "Proje", "Folder"));
  gtk_widget_set_tooltip_text(state->hdr_folder_btn, tr(state, "Klasör aç (Ctrl+O → K)", "Open folder (Ctrl+O → K)"));
  set_action_btn_label(state->hdr_theme_btn, tr(state, "Tema", "Theme"));
  gtk_widget_set_tooltip_text(state->hdr_theme_btn, tr(state, "Renk Paleti & Tema (Ctrl+P)", "Color Palette & Theme (Ctrl+P)"));
  set_action_btn_label(state->run_button, tr(state, "Çalıştır", "Run"));
  gtk_widget_set_tooltip_text(state->run_button, tr(state, "Çalıştır (F5)", "Run (F5)"));
  set_action_btn_label(state->stop_button, tr(state, "Durdur", "Stop"));
  gtk_widget_set_tooltip_text(state->stop_button, tr(state, "Durdur (Shift+F5)", "Stop (Shift+F5)"));

  if (state->rail_files_btn) gtk_widget_set_tooltip_text(state->rail_files_btn, tr(state, "Gezgini Göster/Gizle (Ctrl+B)", "Toggle Explorer (Ctrl+B)"));
  if (state->rail_search_btn) gtk_widget_set_tooltip_text(state->rail_search_btn, tr(state, "Kodda Ara (Ctrl+F)", "Find in File (Ctrl+F)"));
  if (state->rail_snippets_btn) gtk_widget_set_tooltip_text(state->rail_snippets_btn, tr(state, "Olitin Kod Şablonları", "Olitin Code Snippets"));
  if (state->rail_console_btn) gtk_widget_set_tooltip_text(state->rail_console_btn, tr(state, "Konsol (Ctrl+\" / Ctrl+J)", "Console (Ctrl+\" / Ctrl+J)"));
  if (state->rail_palette_btn) gtk_widget_set_tooltip_text(state->rail_palette_btn, tr(state, "Renk Paleti & Tema (Ctrl+P)", "Color Palette & Theme (Ctrl+P)"));
  if (state->rail_settings_btn) gtk_widget_set_tooltip_text(state->rail_settings_btn, tr(state, "Ayarlar (Ctrl+,)", "Settings (Ctrl+,)"));
  if (state->rail_minimap_btn) gtk_widget_set_tooltip_text(state->rail_minimap_btn, tr(state, "Minimap Aç/Kapa (Ctrl+Shift+M)", "Toggle Minimap (Ctrl+Shift+M)"));
  if (state->rail_wrap_btn) gtk_widget_set_tooltip_text(state->rail_wrap_btn, tr(state, "Satır Kaydırma (Alt+Z)", "Word Wrap (Alt+Z)"));
  if (state->rail_zen_btn) gtk_widget_set_tooltip_text(state->rail_zen_btn, tr(state, "Odak Modu (F11)", "Zen Mode (F11)"));

  if (state->snippet_title_lbl) gtk_label_set_text(GTK_LABEL(state->snippet_title_lbl), tr(state, "HIZLI ŞABLONLAR", "QUICK SNIPPETS"));
  if (state->add_file_menu) gtk_widget_set_tooltip_text(state->add_file_menu, tr(state, "Yeni Dosya (Ctrl+N)", "New File (Ctrl+N)"));
  if (state->new_folder_btn) gtk_widget_set_tooltip_text(state->new_folder_btn, tr(state, "Yeni Klasör (Ctrl+M)", "New Folder (Ctrl+M)"));
  if (state->show_all_button) gtk_widget_set_tooltip_text(state->show_all_button, tr(state, "Tüm dosyaları göster", "Show all files"));
  if (state->refresh_btn) gtk_widget_set_tooltip_text(state->refresh_btn, tr(state, "Listeyi yenile", "Refresh list"));
  if (state->open_folder_mini) gtk_widget_set_tooltip_text(state->open_folder_mini, tr(state, "Klasör seç", "Select folder"));
  if (state->nf_title_lbl) gtk_label_set_text(GTK_LABEL(state->nf_title_lbl), tr(state, "YENİ DOSYA", "NEW FILE"));
  if (state->nf_ok_btn) gtk_button_set_label(GTK_BUTTON(state->nf_ok_btn), tr(state, "Oluştur", "Create"));
  if (state->file_filter_entry) gtk_search_entry_set_placeholder_text(GTK_SEARCH_ENTRY(state->file_filter_entry), tr(state, "Dosya filtrele...", "Filter files..."));

  if (state->find_entry) gtk_search_entry_set_placeholder_text(GTK_SEARCH_ENTRY(state->find_entry), tr(state, "Kod içinde ara... (Ctrl+F)", "Find in code... (Ctrl+F)"));
  if (state->replace_entry) gtk_entry_set_placeholder_text(GTK_ENTRY(state->replace_entry), tr(state, "Bununla değiştir... (Ctrl+H)", "Replace with... (Ctrl+H)"));
  if (state->rep_one_btn) gtk_button_set_label(GTK_BUTTON(state->rep_one_btn), tr(state, "Değiştir", "Replace"));
  if (state->rep_all_btn) gtk_button_set_label(GTK_BUTTON(state->rep_all_btn), tr(state, "Tümünü Değiştir", "Replace All"));

  if (state->console_tab_btn) gtk_button_set_label(GTK_BUTTON(state->console_tab_btn), tr(state, "TERMİNAL", "TERMINAL"));
  if (state->problems_tab_btn) {
    GtkWidget* box = gtk_button_get_child(GTK_BUTTON(state->problems_tab_btn));
    if (box) {
      GtkWidget* first = gtk_widget_get_first_child(box);
      if (first && GTK_IS_LABEL(first)) {
        gtk_label_set_text(GTK_LABEL(first), tr(state, "SORUNLAR", "PROBLEMS"));
      }
    }
  }
  if (state->copy_out_btn) gtk_widget_set_tooltip_text(state->copy_out_btn, tr(state, "Çıktıyı kopyala", "Copy output"));
  if (state->clear_out_btn) gtk_widget_set_tooltip_text(state->clear_out_btn, tr(state, "Konsolu temizle", "Clear console"));
  if (state->hide_console_btn) gtk_widget_set_tooltip_text(state->hide_console_btn, tr(state, "Konsolu gizle", "Hide console"));
  if (state->indent_badge) gtk_label_set_text(GTK_LABEL(state->indent_badge), tr(state, "4 Boşluk", "4 Spaces"));
  if (state->diag_status_btn) gtk_widget_set_tooltip_text(state->diag_status_btn, tr(state, "Sorunlar panelini aç", "Open Problems panel"));

  if (!state->project_folder && state->folder_label) {
    gtk_label_set_text(GTK_LABEL(state->folder_label), tr(state, "PROJE AÇILMADI", "NO FOLDER OPEN"));
  }
  update_breadcrumbs(state);
  update_cursor_ui(state);
  if (state->active_tab) apply_diagnostics_to_ui(state, state->active_tab);
}

static void show_settings_dialog(IdeState* state) {
  if (state->settings_window) {
    gtk_window_present(GTK_WINDOW(state->settings_window));
    return;
  }
  state->modal_open = true;
  GtkWidget* dlg = gtk_window_new();
  state->settings_window = dlg;
  gtk_window_set_title(GTK_WINDOW(dlg), tr(state, "Ayarlar — Olitin Studio (Ctrl+,)",
                                           "Settings — Olitin Studio (Ctrl+,)"));
  gtk_window_set_transient_for(GTK_WINDOW(dlg), GTK_WINDOW(state->window));
  gtk_window_set_modal(GTK_WINDOW(dlg), TRUE);
  gtk_window_set_default_size(GTK_WINDOW(dlg), 480, -1);
  gtk_window_set_resizable(GTK_WINDOW(dlg), FALSE);
  gtk_widget_add_css_class(dlg, "studio-dialog");

  GtkWidget* outer = gtk_box_new(GTK_ORIENTATION_VERTICAL, 12);
  gtk_widget_set_margin_top(outer, 16);
  gtk_widget_set_margin_bottom(outer, 16);
  gtk_widget_set_margin_start(outer, 18);
  gtk_widget_set_margin_end(outer, 18);

  // 1. Language row (Türkçe / English)
  GtkWidget* lang_hdr = gtk_label_new(tr(state, "DİL / LANGUAGE", "LANGUAGE / DİL"));
  gtk_widget_add_css_class(lang_hdr, "sidebar-title");
  gtk_widget_set_halign(lang_hdr, GTK_ALIGN_START);
  gtk_box_append(GTK_BOX(outer), lang_hdr);

  GtkWidget* lang_row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  GtkWidget* btn_tr = gtk_button_new_with_label("Türkçe (TR)");
  GtkWidget* btn_en = gtk_button_new_with_label("English (EN)");
  gtk_widget_set_hexpand(btn_tr, TRUE);
  gtk_widget_set_hexpand(btn_en, TRUE);
  gtk_widget_add_css_class(btn_tr, is_en(state) ? "crumb-chip" : "run-btn");
  gtk_widget_add_css_class(btn_en, is_en(state) ? "run-btn" : "crumb-chip");
  gtk_box_append(GTK_BOX(lang_row), btn_tr);
  gtk_box_append(GTK_BOX(lang_row), btn_en);
  gtk_box_append(GTK_BOX(outer), lang_row);

  // 2. Editor & Diagnostics toggles
  GtkWidget* ed_hdr = gtk_label_new(tr(state, "EDİTÖR & DENETİM", "EDITOR & DIAGNOSTICS"));
  gtk_widget_add_css_class(ed_hdr, "sidebar-title");
  gtk_widget_set_halign(ed_hdr, GTK_ALIGN_START);
  gtk_widget_set_margin_top(ed_hdr, 4);
  gtk_box_append(GTK_BOX(outer), ed_hdr);

  auto make_toggle_row = [&](const char* label_txt, bool initial_val,
                             std::function<void(bool)> on_toggle) {
    GtkWidget* row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 10);
    GtkWidget* lbl = gtk_label_new(label_txt);
    gtk_widget_set_halign(lbl, GTK_ALIGN_START);
    gtk_widget_set_hexpand(lbl, TRUE);
    gtk_widget_add_css_class(lbl, "file-name");
    GtkWidget* sw = gtk_switch_new();
    gtk_switch_set_active(GTK_SWITCH(sw), initial_val ? TRUE : FALSE);
    gtk_widget_set_valign(sw, GTK_ALIGN_CENTER);

    struct SwCtx { std::function<void(bool)> cb; };
    SwCtx* sc = new SwCtx{std::move(on_toggle)};
    g_object_set_data_full(G_OBJECT(sw), "sw_ctx", sc,
                           [](gpointer p) { delete static_cast<SwCtx*>(p); });
    g_signal_connect(sw, "state-set",
                     G_CALLBACK(+[](GtkSwitch*, gboolean active, gpointer data) -> gboolean {
                       SwCtx* c = static_cast<SwCtx*>(data);
                       if (c->cb) c->cb(active != FALSE);
                       return FALSE;
                     }),
                     sc);
    gtk_box_append(GTK_BOX(row), lbl);
    gtk_box_append(GTK_BOX(row), sw);
    gtk_box_append(GTK_BOX(outer), row);
  };

  make_toggle_row(
      tr(state, "Canlı Hata & Uyarı Denetimi (çalıştırmadan)",
         "Live Error & Warning Checking (without running)"),
      state->live_diagnostics, [state](bool v) {
        state->live_diagnostics = v;
        save_settings_to_disk(state);
        schedule_diagnostics(state, true);
      });

  make_toggle_row(
      tr(state, "Son açık klasör ve dosyaları açılışta geri yükle",
         "Restore last open folder and tabs on startup"),
      state->restore_session, [state](bool v) {
        state->restore_session = v;
        save_settings_to_disk(state);
      });

  make_toggle_row(
      tr(state, "Satır Kaydırma (Word Wrap)", "Word Wrap"),
      state->word_wrap, [state](bool v) {
        state->word_wrap = v;
        apply_panel_states(state);
        save_settings_to_disk(state);
      });

  make_toggle_row(
      tr(state, "Minimap Göster", "Show Minimap"),
      state->minimap_visible, [state](bool v) {
        state->minimap_visible = v;
        apply_panel_states(state);
        save_settings_to_disk(state);
      });

  // 3. Font size row
  GtkWidget* font_row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  GtkWidget* font_lbl = gtk_label_new(tr(state, "Yazı Boyutu (Ctrl + Scroll)", "Font Size (Ctrl + Scroll)"));
  gtk_widget_set_halign(font_lbl, GTK_ALIGN_START);
  gtk_widget_set_hexpand(font_lbl, TRUE);
  gtk_widget_add_css_class(font_lbl, "file-name");
  GtkWidget* f_minus = gtk_button_new_with_label("−");
  gtk_widget_add_css_class(f_minus, "crumb-chip");
  GtkWidget* f_val = gtk_label_new((std::to_string(state->font_pt) + "pt").c_str());
  gtk_widget_add_css_class(f_val, "crumb-zoom");
  GtkWidget* f_plus = gtk_button_new_with_label("+");
  gtk_widget_add_css_class(f_plus, "crumb-chip");
  gtk_box_append(GTK_BOX(font_row), font_lbl);
  gtk_box_append(GTK_BOX(font_row), f_minus);
  gtk_box_append(GTK_BOX(font_row), f_val);
  gtk_box_append(GTK_BOX(font_row), f_plus);
  gtk_box_append(GTK_BOX(outer), font_row);

  struct FontCtx { IdeState* state; GtkWidget* lbl; int delta; };
  auto wire_font = [](GtkWidget* b, IdeState* st, GtkWidget* l, int d) {
    FontCtx* fc = new FontCtx{st, l, d};
    g_object_set_data_full(G_OBJECT(b), "fc", fc, [](gpointer p) { delete static_cast<FontCtx*>(p); });
    g_signal_connect(b, "clicked",
                     G_CALLBACK(+[](GtkButton*, gpointer data) {
                       FontCtx* c = static_cast<FontCtx*>(data);
                       c->state->font_pt = std::max(8, std::min(28, c->state->font_pt + c->delta));
                       update_font_css(c->state);
                       update_gutter_width(c->state);
                       gtk_widget_queue_draw(c->state->line_gutter);
                       std::string z = std::to_string(c->state->font_pt) + "pt";
                       gtk_label_set_text(GTK_LABEL(c->lbl), z.c_str());
                       save_settings_to_disk(c->state);
                     }),
                     fc);
  };
  wire_font(f_minus, state, f_val, -1);
  wire_font(f_plus, state, f_val, 1);

  // 4. Footer: Open Color Palette + Close
  GtkWidget* foot = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  gtk_widget_set_margin_top(foot, 8);
  GtkWidget* pal_btn = gtk_button_new_with_label(
      tr(state, "Renk Paletini Aç (Ctrl+P)", "Open Color Palette (Ctrl+P)"));
  GtkWidget* sp = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_hexpand(sp, TRUE);
  GtkWidget* close_btn = gtk_button_new_with_label(tr(state, "Kapat", "Close"));
  gtk_widget_add_css_class(close_btn, "run-btn");
  gtk_box_append(GTK_BOX(foot), pal_btn);
  gtk_box_append(GTK_BOX(foot), sp);
  gtk_box_append(GTK_BOX(foot), close_btn);
  gtk_box_append(GTK_BOX(outer), foot);

  gtk_window_set_child(GTK_WINDOW(dlg), outer);

  struct SetCtx { IdeState* state; GtkWidget* dlg; };
  SetCtx* sctx = new SetCtx{state, dlg};
  g_object_set_data_full(G_OBJECT(dlg), "sctx", sctx,
                         [](gpointer p) { delete static_cast<SetCtx*>(p); });

  auto switch_lang = +[](IdeState* st, GtkWidget* w, const char* lang) {
    st->language = lang;
    save_settings_to_disk(st);
    apply_language_ui(st);
    st->modal_open = false;
    st->settings_window = nullptr;
    gtk_window_destroy(GTK_WINDOW(w));
    // Reopen settings immediately in the new language!
    show_settings_dialog(st);
  };
  struct LangBtnCtx { IdeState* state; GtkWidget* dlg; const char* lang; void (*fn)(IdeState*, GtkWidget*, const char*); };
  auto wire_lang = [&](GtkWidget* b, const char* code) {
    LangBtnCtx* lc = new LangBtnCtx{state, dlg, code, switch_lang};
    g_object_set_data_full(G_OBJECT(b), "lc", lc, [](gpointer p) { delete static_cast<LangBtnCtx*>(p); });
    g_signal_connect(b, "clicked",
                     G_CALLBACK(+[](GtkButton*, gpointer data) {
                       LangBtnCtx* c = static_cast<LangBtnCtx*>(data);
                       c->fn(c->state, c->dlg, c->lang);
                     }),
                     lc);
  };
  wire_lang(btn_tr, "tr");
  wire_lang(btn_en, "en");

  g_signal_connect(pal_btn, "clicked",
                   G_CALLBACK(+[](GtkButton*, gpointer data) {
                     SetCtx* c = static_cast<SetCtx*>(data);
                     IdeState* st = c->state;
                     st->modal_open = false;
                     st->settings_window = nullptr;
                     gtk_window_destroy(GTK_WINDOW(c->dlg));
                     show_theme_palette_dialog(st);
                   }),
                   sctx);
  g_signal_connect(close_btn, "clicked",
                   G_CALLBACK(+[](GtkButton*, gpointer data) {
                     SetCtx* c = static_cast<SetCtx*>(data);
                     c->state->modal_open = false;
                     c->state->settings_window = nullptr;
                     gtk_window_destroy(GTK_WINDOW(c->dlg));
                   }),
                   sctx);
  g_signal_connect(dlg, "close-request",
                   G_CALLBACK(+[](GtkWindow*, gpointer data) -> gboolean {
                     SetCtx* c = static_cast<SetCtx*>(data);
                     c->state->modal_open = false;
                     c->state->settings_window = nullptr;
                     return FALSE;
                   }),
                   sctx);
  GtkEventController* kctrl = gtk_event_controller_key_new();
  g_signal_connect(kctrl, "key-pressed",
                   G_CALLBACK(+[](GtkEventControllerKey*, guint kv, guint,
                                  GdkModifierType, gpointer data) -> gboolean {
                     if (kv == GDK_KEY_Escape) {
                       SetCtx* c = static_cast<SetCtx*>(data);
                       c->state->modal_open = false;
                       c->state->settings_window = nullptr;
                       gtk_window_destroy(GTK_WINDOW(c->dlg));
                       return TRUE;
                     }
                     return FALSE;
                   }),
                   sctx);
  gtk_widget_add_controller(dlg, kctrl);

  gtk_window_present(GTK_WINDOW(dlg));
}

static bool restore_session_from_disk(IdeState* state) {
  if (!state || !state->restore_session) return false;
  std::string path = studio_config_file("session.ini");
  if (!g_file_test(path.c_str(), G_FILE_TEST_IS_REGULAR)) return false;

  GKeyFile* kf = g_key_file_new();
  if (!g_key_file_load_from_file(kf, path.c_str(), G_KEY_FILE_NONE, nullptr)) {
    g_key_file_free(kf);
    return false;
  }

  bool restored_any = false;
  char* folder = g_key_file_get_string(kf, "Session", "project_folder", nullptr);
  if (folder && *folder && g_file_test(folder, G_FILE_TEST_IS_DIR)) {
    g_free(state->project_folder);
    state->project_folder = g_strdup(folder);
    restored_any = true;
  }
  g_free(folder);

  gsize exp_len = 0;
  char** exp_list = g_key_file_get_string_list(kf, "Session", "expanded_dirs", &exp_len, nullptr);
  if (exp_list) {
    for (gsize i = 0; i < exp_len; ++i) {
      if (exp_list[i] && g_file_test(exp_list[i], G_FILE_TEST_IS_DIR)) {
        state->expanded_dirs.insert(exp_list[i]);
      }
    }
    g_strfreev(exp_list);
  }

  char* active_f = g_key_file_get_string(kf, "Session", "active_file", nullptr);
  std::string active_target(active_f ? active_f : "");
  g_free(active_f);

  gsize files_len = 0;
  char** files_list = g_key_file_get_string_list(kf, "Session", "open_files", &files_len, nullptr);
  if (files_list) {
    for (gsize i = 0; i < files_len; ++i) {
      if (files_list[i] && g_file_test(files_list[i], G_FILE_TEST_IS_REGULAR)) {
        open_file(state, files_list[i]);
        restored_any = true;
      }
    }
    g_strfreev(files_list);
  }

  GError* err = nullptr;
  int cl = g_key_file_get_integer(kf, "Session", "active_cursor_line", &err);
  if (!err && cl >= 1) state->saved_cursor_line = cl;
  g_clear_error(&err);
  int cc = g_key_file_get_integer(kf, "Session", "active_cursor_col", &err);
  if (!err && cc >= 1) state->saved_cursor_col = cc;
  g_clear_error(&err);

  if (!active_target.empty()) {
    if (EditorTab* act = find_tab_by_path(state, active_target.c_str())) {
      switch_to_tab(state, act);
      jump_to_line_col(state, state->saved_cursor_line, state->saved_cursor_col);
    }
  }
  if (state->project_folder) {
    refresh_file_list(state);
    update_breadcrumbs(state);
  }

  g_key_file_free(kf);
  return restored_any && !state->tabs.empty();
}

static void toggle_zen_mode(IdeState* state) {
  if (!state->zen_mode) {
    state->prev_sidebar_before_zen = state->sidebar_visible;
    state->prev_console_before_zen = state->console_visible;
    state->sidebar_visible = false;
    state->console_visible = false;
    state->zen_mode = true;
  } else {
    state->sidebar_visible = state->prev_sidebar_before_zen;
    state->console_visible = state->prev_console_before_zen;
    state->zen_mode = false;
  }
  apply_panel_states(state);
  save_settings_to_disk(state);
}

static void toggle_minimap(IdeState* state) {
  state->minimap_visible = !state->minimap_visible;
  apply_panel_states(state);
  if (state->minimap_visible && state->minimap) {
    gtk_widget_queue_draw(state->minimap);
  }
  save_settings_to_disk(state);
}

static void toggle_wrap(IdeState* state) {
  state->word_wrap = !state->word_wrap;
  apply_panel_states(state);
  save_settings_to_disk(state);
}

static bool should_indent_after(const std::string& raw_line) {
  std::string t = trim_copy(raw_line);
  if (t.empty()) return false;
  if (!t.empty() && t[0] == '|' && (t.size() == 1 || (t[1] != '?' && t[1] != '!'))) return false;
  if (t.back() == '{' || t.back() == ':') return true;
  if (t.size() >= 4 && t.compare(t.size() - 4, 4, " end") == 0) return false;

  size_t wlen = 0;
  while (wlen < t.size() &&
         (std::isalnum(static_cast<unsigned char>(t[wlen])) || t[wlen] == '_')) {
    ++wlen;
  }
  return word_in_list(t.substr(0, wlen), kBlockOpeners);
}

static gboolean on_editor_key_pressed(GtkEventControllerKey*, guint keyval,
                                      guint, GdkModifierType mods,
                                      gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (!state->active_tab) return FALSE;
  GtkTextBuffer* buffer = state->active_tab->buffer;

  if (state->ac_visible && !(mods & (GDK_CONTROL_MASK | GDK_ALT_MASK))) {
    if (keyval == GDK_KEY_Down) {
      ac_select_index(state, state->ac_selected + 1);
      return TRUE;
    }
    if (keyval == GDK_KEY_Up) {
      ac_select_index(state, state->ac_selected - 1);
      return TRUE;
    }
    if (keyval == GDK_KEY_Tab || keyval == GDK_KEY_Return || keyval == GDK_KEY_KP_Enter) {
      accept_autocomplete(state);
      return TRUE;
    }
    if (keyval == GDK_KEY_Escape) {
      hide_autocomplete(state);
      return TRUE;
    }
  }

  if (keyval == GDK_KEY_Tab &&
      !(mods & (GDK_CONTROL_MASK | GDK_ALT_MASK | GDK_SHIFT_MASK))) {
    gtk_text_buffer_begin_user_action(buffer);
    gtk_text_buffer_delete_selection(buffer, TRUE, TRUE);
    gtk_text_buffer_insert_at_cursor(buffer, "    ", 4);
    gtk_text_buffer_end_user_action(buffer);
    return TRUE;
  }

  if (keyval == GDK_KEY_ISO_Left_Tab) {
    GtkTextIter iter;
    gtk_text_buffer_get_iter_at_mark(buffer, &iter,
                                     gtk_text_buffer_get_insert(buffer));
    GtkTextIter ls = iter;
    gtk_text_iter_set_line_offset(&ls, 0);
    GtkTextIter le = ls;
    int removed = 0;
    while (removed < 4 && !gtk_text_iter_ends_line(&le)) {
      gunichar c = gtk_text_iter_get_char(&le);
      if (c == ' ') {
        gtk_text_iter_forward_char(&le);
        ++removed;
      } else if (c == '\t') {
        gtk_text_iter_forward_char(&le);
        break;
      } else {
        break;
      }
    }
    if (!gtk_text_iter_equal(&ls, &le)) {
      gtk_text_buffer_begin_user_action(buffer);
      gtk_text_buffer_delete(buffer, &ls, &le);
      gtk_text_buffer_end_user_action(buffer);
    }
    return TRUE;
  }

  if ((keyval == GDK_KEY_Return || keyval == GDK_KEY_KP_Enter) &&
      !(mods & (GDK_CONTROL_MASK | GDK_ALT_MASK))) {
    gtk_text_buffer_begin_user_action(buffer);
    gtk_text_buffer_delete_selection(buffer, TRUE, TRUE);

    GtkTextIter iter;
    gtk_text_buffer_get_iter_at_mark(buffer, &iter,
                                     gtk_text_buffer_get_insert(buffer));
    GtkTextIter ls = iter;
    gtk_text_iter_set_line_offset(&ls, 0);
    char* prefix_c = gtk_text_buffer_get_text(buffer, &ls, &iter, FALSE);
    std::string prefix(prefix_c ? prefix_c : "");
    g_free(prefix_c);

    std::string indent;
    for (char ch : prefix) {
      if (ch == ' ' || ch == '\t') indent += ch;
      else break;
    }
    if (should_indent_after(prefix)) indent += "    ";

    std::string insert_str = "\n" + indent;
    gtk_text_buffer_insert_at_cursor(buffer, insert_str.c_str(), -1);
    gtk_text_buffer_end_user_action(buffer);
    gtk_text_view_scroll_mark_onscreen(GTK_TEXT_VIEW(state->text_view),
                                       gtk_text_buffer_get_insert(buffer));
    return TRUE;
  }

  return FALSE;
}

static void cancel_chord(IdeState* state) {
  if (state->chord_timer_id) {
    g_source_remove(state->chord_timer_id);
    state->chord_timer_id = 0;
  }
  state->pending_chord = CHORD_NONE;
}

static gboolean on_chord_timeout(gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  PendingChord ch = state->pending_chord;
  state->chord_timer_id = 0;
  state->pending_chord = CHORD_NONE;
  if (state->shutting_down) return G_SOURCE_REMOVE;

  if (ch == CHORD_O) {
    show_open_dialog(state);
  } else if (ch == CHORD_K) {
    if (state->active_tab) request_close_tab(state, state->active_tab);
  }
  return G_SOURCE_REMOVE;
}

static void start_chord(IdeState* state, PendingChord ch, const char* hint) {
  cancel_chord(state);
  state->pending_chord = ch;
  set_status(state, hint, "dot-warn");
  state->chord_timer_id = g_timeout_add(450, on_chord_timeout, state);
}

static bool is_text_input_widget(GtkWidget* w) {
  while (w) {
    if (GTK_IS_TEXT_VIEW(w) || GTK_IS_EDITABLE(w) || GTK_IS_TEXT(w)) return true;
    w = gtk_widget_get_parent(w);
  }
  return false;
}

static void duplicate_current_line(IdeState* state) {
  if (!state->active_tab) return;
  GtkTextBuffer* buf = state->active_tab->buffer;
  GtkTextIter cur;
  gtk_text_buffer_get_iter_at_mark(buf, &cur, gtk_text_buffer_get_insert(buf));
  GtkTextIter ls = cur;
  gtk_text_iter_set_line_offset(&ls, 0);
  GtkTextIter le = ls;
  if (!gtk_text_iter_ends_line(&le)) gtk_text_iter_forward_to_line_end(&le);
  char* txt = gtk_text_buffer_get_text(buf, &ls, &le, FALSE);
  std::string ins = "\n" + std::string(txt ? txt : "");
  g_free(txt);
  gtk_text_buffer_begin_user_action(buf);
  gtk_text_buffer_insert(buf, &le, ins.c_str(), -1);
  gtk_text_buffer_end_user_action(buf);
}

static void toggle_comment_lines(IdeState* state) {
  if (!state->active_tab) return;
  GtkTextBuffer* buf = state->active_tab->buffer;
  GtkTextIter s, e;
  if (!gtk_text_buffer_get_selection_bounds(buf, &s, &e)) {
    gtk_text_buffer_get_iter_at_mark(buf, &s, gtk_text_buffer_get_insert(buf));
    e = s;
  }
  int first_l = gtk_text_iter_get_line(&s);
  int last_l = gtk_text_iter_get_line(&e);
  gtk_text_buffer_begin_user_action(buf);
  for (int l = first_l; l <= last_l; ++l) {
    GtkTextIter ls, le;
    gtk_text_buffer_get_iter_at_line(buf, &ls, l);
    le = ls;
    if (!gtk_text_iter_ends_line(&le)) gtk_text_iter_forward_to_line_end(&le);
    char* line_c = gtk_text_buffer_get_text(buf, &ls, &le, FALSE);
    std::string line(line_c ? line_c : "");
    g_free(line_c);
    size_t i = 0;
    while (i < line.size() && (line[i] == ' ' || line[i] == '\t')) ++i;
    if (i < line.size() && line[i] == '|' &&
        (i + 1 >= line.size() || (line[i + 1] != '?' && line[i + 1] != '!'))) {
      int del_len = (i + 1 < line.size() && line[i + 1] == ' ') ? 2 : 1;
      GtkTextIter d0, d1;
      gtk_text_buffer_get_iter_at_line_offset(buf, &d0, l, static_cast<gint>(i));
      gtk_text_buffer_get_iter_at_line_offset(buf, &d1, l, static_cast<gint>(i) + del_len);
      gtk_text_buffer_delete(buf, &d0, &d1);
    } else {
      GtkTextIter ins_it;
      gtk_text_buffer_get_iter_at_line_offset(buf, &ins_it, l, static_cast<gint>(i));
      gtk_text_buffer_insert(buf, &ins_it, "| ", 2);
    }
  }
  gtk_text_buffer_end_user_action(buf);
}

static void move_current_line(IdeState* state, int dir) {
  if (!state->active_tab) return;
  GtkTextBuffer* buf = state->active_tab->buffer;
  int total = gtk_text_buffer_get_line_count(buf);
  GtkTextIter cur;
  gtk_text_buffer_get_iter_at_mark(buf, &cur, gtk_text_buffer_get_insert(buf));
  int l = gtk_text_iter_get_line(&cur);
  int col = gtk_text_iter_get_line_offset(&cur);
  int tgt = l + dir;
  if (tgt < 0 || tgt >= total) return;

  auto get_line_str = [&](int ln) -> std::string {
    GtkTextIter a, b;
    gtk_text_buffer_get_iter_at_line(buf, &a, ln);
    b = a;
    if (!gtk_text_iter_ends_line(&b)) gtk_text_iter_forward_to_line_end(&b);
    char* t = gtk_text_buffer_get_text(buf, &a, &b, FALSE);
    std::string out(t ? t : "");
    g_free(t);
    return out;
  };
  std::string s1 = get_line_str(l);
  std::string s2 = get_line_str(tgt);

  int top = std::min(l, tgt);
  int bot = std::max(l, tgt);
  GtkTextIter a, b;
  gtk_text_buffer_get_iter_at_line(buf, &a, top);
  gtk_text_buffer_get_iter_at_line(buf, &b, bot);
  if (!gtk_text_iter_ends_line(&b)) gtk_text_iter_forward_to_line_end(&b);
  std::string rep = (dir < 0) ? (s1 + "\n" + s2) : (s2 + "\n" + s1);
  gtk_text_buffer_begin_user_action(buf);
  gtk_text_buffer_delete(buf, &a, &b);
  gtk_text_buffer_get_iter_at_line(buf, &a, top);
  gtk_text_buffer_insert(buf, &a, rep.c_str(), -1);
  gtk_text_buffer_end_user_action(buf);

  GtkTextIter nc;
  gtk_text_buffer_get_iter_at_line(buf, &nc, tgt);
  int max_c = gtk_text_iter_get_chars_in_line(&nc);
  gtk_text_iter_set_line_offset(&nc, std::min(col, std::max(0, max_c - 1)));
  gtk_text_buffer_place_cursor(buf, &nc);
}

static void show_go_to_line_dialog(IdeState* state) {
  if (!state->active_tab) return;
  int total = gtk_text_buffer_get_line_count(state->active_tab->buffer);
  std::string sub = "Gitmek istediğiniz satır numarasını girin (1 - " + std::to_string(total) + "):";
  show_input_dialog(
      state, "Satıra Git (Ctrl+G)", sub.c_str(), "1", "", "Git",
      [state](const std::string& val) {
        if (!state->active_tab) return;
        int ln = std::atoi(val.c_str());
        if (ln < 1) ln = 1;
        int max_l = gtk_text_buffer_get_line_count(state->active_tab->buffer);
        if (ln > max_l) ln = max_l;
        GtkTextIter it;
        gtk_text_buffer_get_iter_at_line(state->active_tab->buffer, &it, ln - 1);
        gtk_text_buffer_place_cursor(state->active_tab->buffer, &it);
        gtk_text_view_scroll_to_iter(GTK_TEXT_VIEW(state->text_view), &it, 0.2,
                                     TRUE, 0.0, 0.5);
        gtk_widget_grab_focus(state->text_view);
      });
}

static void cycle_tabs(IdeState* state, int delta) {
  if (state->tabs.size() <= 1 || !state->active_tab) return;
  auto it = std::find(state->tabs.begin(), state->tabs.end(), state->active_tab);
  if (it == state->tabs.end()) return;
  int idx = static_cast<int>(it - state->tabs.begin());
  int n = static_cast<int>(state->tabs.size());
  int nxt = (idx + delta + n) % n;
  switch_to_tab(state, state->tabs[static_cast<size_t>(nxt)]);
}

static bool is_terminal_toggle_key(guint keyval, guint keycode) {
  return keyval == GDK_KEY_quotedbl || keyval == GDK_KEY_eacute ||
         keyval == GDK_KEY_grave || keyval == GDK_KEY_asciitilde ||
         keyval == GDK_KEY_dead_grave || keycode == 49 || keycode == 0xC0;
}

static gboolean on_window_key_pressed(GtkEventControllerKey*, guint keyval,
                                      guint keycode, GdkModifierType mods,
                                      gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (state->modal_open) return FALSE;

  bool ctrl = ((mods & GDK_CONTROL_MASK) != 0) || ((mods & GDK_META_MASK) != 0);
  bool shift = (mods & GDK_SHIFT_MASK) != 0;
  bool alt = (mods & GDK_ALT_MASK) != 0;
  guint lower = gdk_keyval_to_lower(keyval);

  if (keyval == GDK_KEY_Control_L || keyval == GDK_KEY_Control_R ||
      keyval == GDK_KEY_Shift_L || keyval == GDK_KEY_Shift_R ||
      keyval == GDK_KEY_Alt_L || keyval == GDK_KEY_Alt_R ||
      keyval == GDK_KEY_Meta_L || keyval == GDK_KEY_Meta_R) {
    return FALSE;
  }

  // 1. Complete pending chord shortcuts: (Ctrl+O)+K -> Open Folder, (Ctrl+K)+O -> Close Folder
  if (state->pending_chord != CHORD_NONE) {
    PendingChord active_chord = state->pending_chord;
    if (active_chord == CHORD_O && lower == GDK_KEY_k) {
      cancel_chord(state);
      show_folder_dialog(state);
      return TRUE;
    }
    if (active_chord == CHORD_K && lower == GDK_KEY_o) {
      cancel_chord(state);
      request_close_folder(state);
      return TRUE;
    }
    cancel_chord(state);
    if (keyval == GDK_KEY_Escape) {
      set_status(state, "Kısayol iptal edildi", "dot-idle");
      return TRUE;
    }
  }

  // 2. Function & global non-Ctrl shortcuts
  if (keyval == GDK_KEY_F5) {
    if (shift) stop_project(state);
    else run_project(state);
    return TRUE;
  }
  if (keyval == GDK_KEY_F11) {
    toggle_zen_mode(state);
    return TRUE;
  }
  if (keyval == GDK_KEY_F2 && !ctrl && !alt) {
    if (!state->selected_explorer_path.empty()) {
      rename_explorer_item(state, state->selected_explorer_path);
      return TRUE;
    }
    return FALSE;
  }
  if (keyval == GDK_KEY_Delete && !ctrl && !alt) {
    GtkWidget* focused = gtk_window_get_focus(GTK_WINDOW(state->window));
    if (!is_text_input_widget(focused) && !state->selected_explorer_path.empty()) {
      delete_explorer_item(state, state->selected_explorer_path);
      return TRUE;
    }
  }
  if (alt && lower == GDK_KEY_z) {
    toggle_wrap(state);
    return TRUE;
  }
  if (alt && keyval == GDK_KEY_Up) {
    move_current_line(state, -1);
    return TRUE;
  }
  if (alt && keyval == GDK_KEY_Down) {
    move_current_line(state, 1);
    return TRUE;
  }
  if (keyval == GDK_KEY_Escape) {
    if (state->ac_visible) {
      hide_autocomplete(state);
      return TRUE;
    }
    if (gtk_widget_get_visible(state->find_bar)) {
      toggle_find_bar(state, false, false);
      return TRUE;
    }
  }

  // 3. Ctrl shortcuts
  if (ctrl && !alt) {
    if (keyval == GDK_KEY_Tab || keyval == GDK_KEY_ISO_Left_Tab) {
      bool go_left = shift || (keyval == GDK_KEY_ISO_Left_Tab);
      cycle_tabs(state, go_left ? -1 : 1);
      return TRUE;
    }
    if (keyval == GDK_KEY_space) {
      gtk_widget_grab_focus(state->text_view);
      update_autocomplete(state, true);
      return TRUE;
    }
    if (is_terminal_toggle_key(keyval, keycode) || lower == GDK_KEY_j) {
      state->console_visible = !state->console_visible;
      apply_panel_states(state);
      return TRUE;
    }
    if (lower == GDK_KEY_s) {
      if (state->active_tab) {
        if (shift || !state->active_tab->file_path)
          show_save_dialog(state, state->active_tab, false, false);
        else
          save_tab(state, state->active_tab, state->active_tab->file_path);
      }
      return TRUE;
    }
    if (lower == GDK_KEY_n) {
      create_new_file_in_dir(state, get_active_explorer_target_dir(state));
      return TRUE;
    }
    if (lower == GDK_KEY_m) {
      if (shift) {
        toggle_minimap(state);
      } else {
        create_new_folder_in_dir(state, get_active_explorer_target_dir(state));
      }
      return TRUE;
    }
    if (lower == GDK_KEY_o) {
      start_chord(state, CHORD_O, "Ctrl+O... (K: Klasör Aç, beklenmezse Dosya Aç)");
      return TRUE;
    }
    if (lower == GDK_KEY_k) {
      start_chord(state, CHORD_K, "Ctrl+K... (O: Klasörü Kapat, beklenmezse Dosyayı Kapat)");
      return TRUE;
    }
    if (lower == GDK_KEY_w) {
      if (state->active_tab) request_close_tab(state, state->active_tab);
      return TRUE;
    }
    if (lower == GDK_KEY_f) {
      bool vis = gtk_widget_get_visible(state->find_bar) != FALSE;
      if (vis && !state->replace_visible) {
        toggle_find_bar(state, false, false);
      } else {
        toggle_find_bar(state, true, false);
      }
      return TRUE;
    }
    if (lower == GDK_KEY_h) {
      bool vis = gtk_widget_get_visible(state->find_bar) != FALSE;
      if (vis && state->replace_visible) {
        toggle_find_bar(state, false, false);
      } else {
        toggle_find_bar(state, true, true);
      }
      return TRUE;
    }
    if (lower == GDK_KEY_p) {
      show_theme_palette_dialog(state);
      return TRUE;
    }
    if (keyval == GDK_KEY_comma) {
      show_settings_dialog(state);
      return TRUE;
    }
    if (lower == GDK_KEY_b) {
      state->sidebar_visible = !state->sidebar_visible;
      apply_panel_states(state);
      return TRUE;
    }
    if (lower == GDK_KEY_d) {
      duplicate_current_line(state);
      return TRUE;
    }
    if (keyval == GDK_KEY_slash || keyval == GDK_KEY_KP_Divide) {
      toggle_comment_lines(state);
      return TRUE;
    }
    if (lower == GDK_KEY_g) {
      show_go_to_line_dialog(state);
      return TRUE;
    }
    if (keyval == GDK_KEY_plus || keyval == GDK_KEY_equal ||
        keyval == GDK_KEY_KP_Add) {
      state->font_pt = std::min(28, state->font_pt + 1);
      save_settings_to_disk(state);
      update_font_css(state);
      update_gutter_width(state);
      gtk_widget_queue_draw(state->line_gutter);
      return TRUE;
    }
    if (keyval == GDK_KEY_minus || keyval == GDK_KEY_KP_Subtract) {
      state->font_pt = std::max(8, state->font_pt - 1);
      save_settings_to_disk(state);
      update_font_css(state);
      update_gutter_width(state);
      gtk_widget_queue_draw(state->line_gutter);
      return TRUE;
    }
    if (keyval == GDK_KEY_0) {
      state->font_pt = 11;
      update_font_css(state);
      update_gutter_width(state);
      gtk_widget_queue_draw(state->line_gutter);
      return TRUE;
    }
  }

  // 4. Auto-Focus Editor Redirect (when focus is on sidebar/tab/buttons instead of a text box)
  GtkWidget* focused = gtk_window_get_focus(GTK_WINDOW(state->window));
  if (state->active_tab && state->text_view && !is_text_input_widget(focused)) {
    GtkTextBuffer* buf = state->active_tab->buffer;
    GdkClipboard* clip = gdk_display_get_clipboard(gdk_display_get_default());
    if (ctrl && !alt && !shift) {
      if (lower == GDK_KEY_a) {
        gtk_widget_grab_focus(state->text_view);
        GtkTextIter s, e;
        gtk_text_buffer_get_bounds(buf, &s, &e);
        gtk_text_buffer_select_range(buf, &s, &e);
        return TRUE;
      }
      if (lower == GDK_KEY_c) {
        gtk_widget_grab_focus(state->text_view);
        gtk_text_buffer_copy_clipboard(buf, clip);
        return TRUE;
      }
      if (lower == GDK_KEY_x) {
        gtk_widget_grab_focus(state->text_view);
        gtk_text_buffer_cut_clipboard(buf, clip, TRUE);
        return TRUE;
      }
      if (lower == GDK_KEY_v) {
        gtk_widget_grab_focus(state->text_view);
        gtk_text_buffer_paste_clipboard(buf, clip, nullptr, TRUE);
        return TRUE;
      }
      if (lower == GDK_KEY_z) {
        gtk_widget_grab_focus(state->text_view);
        gtk_text_buffer_undo(buf);
        return TRUE;
      }
      if (lower == GDK_KEY_y) {
        gtk_widget_grab_focus(state->text_view);
        gtk_text_buffer_redo(buf);
        return TRUE;
      }
    }
    if (!ctrl && !alt) {
      gunichar uc = gdk_keyval_to_unicode(keyval);
      if (uc >= 32 && uc != 127 &&
          keyval != GDK_KEY_Return && keyval != GDK_KEY_KP_Enter &&
          keyval != GDK_KEY_Tab && keyval != GDK_KEY_ISO_Left_Tab &&
          keyval != GDK_KEY_Escape && keyval != GDK_KEY_BackSpace &&
          keyval != GDK_KEY_Delete) {
        char u8[8];
        int len = g_unichar_to_utf8(uc, u8);
        if (len > 0) {
          gtk_widget_grab_focus(state->text_view);
          gtk_text_buffer_begin_user_action(buf);
          gtk_text_buffer_delete_selection(buf, TRUE, TRUE);
          gtk_text_buffer_insert_at_cursor(buf, u8, len);
          gtk_text_buffer_end_user_action(buf);
          return TRUE;
        }
      }
    }
  }

  return FALSE;
}

// ---------------------------------------------------------------------------
// UI Callback'leri
// ---------------------------------------------------------------------------

static void new_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  create_new_file_in_dir(state, get_active_explorer_target_dir(state));
}
static void new_folder_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  create_new_folder_in_dir(state, get_active_explorer_target_dir(state));
}
static void on_replace_one_clicked(GtkWidget*, gpointer data) {
  replace_current(static_cast<IdeState*>(data));
}
static void on_replace_all_clicked(GtkWidget*, gpointer data) {
  replace_all(static_cast<IdeState*>(data));
}
static void palette_clicked(GtkWidget*, gpointer data) {
  show_theme_palette_dialog(static_cast<IdeState*>(data));
}
static void settings_clicked(GtkWidget*, gpointer data) {
  show_settings_dialog(static_cast<IdeState*>(data));
}
static void on_console_tab_clicked(GtkWidget*, gpointer data) {
  switch_bottom_panel(static_cast<IdeState*>(data), false);
}
static void on_problems_tab_clicked(GtkWidget*, gpointer data) {
  switch_bottom_panel(static_cast<IdeState*>(data), true);
}
static void on_diag_status_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (state->console_visible && state->showing_problems) {
    state->console_visible = false;
    apply_panel_states(state);
  } else {
    switch_bottom_panel(state, true);
  }
}
static gboolean on_editor_scroll(GtkEventControllerScroll* ctrl, double,
                                 double dy, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (!state || state->shutting_down) return FALSE;
  GdkModifierType mods = gtk_event_controller_get_current_event_state(
      GTK_EVENT_CONTROLLER(ctrl));
  bool has_ctrl = ((mods & GDK_CONTROL_MASK) != 0) || ((mods & GDK_META_MASK) != 0);
  if (!has_ctrl) return FALSE;
  if (dy < 0.0) {
    state->font_pt = std::min(28, state->font_pt + 1);
  } else if (dy > 0.0) {
    state->font_pt = std::max(8, state->font_pt - 1);
  } else {
    return FALSE;
  }
  update_font_css(state);
  update_gutter_width(state);
  if (state->line_gutter) gtk_widget_queue_draw(state->line_gutter);
  save_settings_to_disk(state);
  return TRUE;
}
static void open_clicked(GtkWidget*, gpointer data) {
  show_open_dialog(static_cast<IdeState*>(data));
}
static void save_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (!state->active_tab) return;
  if (state->active_tab->file_path)
    save_tab(state, state->active_tab, state->active_tab->file_path);
  else
    show_save_dialog(state, state->active_tab);
}
static void folder_clicked(GtkWidget*, gpointer data) {
  show_folder_dialog(static_cast<IdeState*>(data));
}
static void run_clicked(GtkWidget*, gpointer data) {
  run_project(static_cast<IdeState*>(data));
}
static void stop_clicked(GtkWidget*, gpointer data) {
  stop_project(static_cast<IdeState*>(data));
}
static void clear_output_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  set_output(state, "");
  set_exec_meta(state, "", "meta-idle");
}
static void copy_output_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  std::string out =
      buffer_text(gtk_text_view_get_buffer(GTK_TEXT_VIEW(state->output_view)));
  gdk_clipboard_set_text(gdk_display_get_clipboard(gdk_display_get_default()),
                         out.c_str());
  set_status(state, "Çıktı panoya kopyalandı", "dot-ok");
}
static void toggle_sidebar_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  state->sidebar_visible = !state->sidebar_visible;
  apply_panel_states(state);
}
static void toggle_search_clicked(GtkWidget*, gpointer data) {
  toggle_find_bar(static_cast<IdeState*>(data), false, false);
}
static void toggle_console_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  state->console_visible = !state->console_visible;
  apply_panel_states(state);
}
static void toggle_minimap_clicked(GtkWidget*, gpointer data) {
  toggle_minimap(static_cast<IdeState*>(data));
}
static void toggle_wrap_clicked(GtkWidget*, gpointer data) {
  toggle_wrap(static_cast<IdeState*>(data));
}
static void toggle_zen_clicked(GtkWidget*, gpointer data) {
  toggle_zen_mode(static_cast<IdeState*>(data));
}
static void refresh_clicked(GtkWidget*, gpointer data) {
  refresh_file_list(static_cast<IdeState*>(data));
}
static void file_filter_changed(GtkWidget*, gpointer data) {
  refresh_file_list(static_cast<IdeState*>(data));
}
static void show_all_toggled(GtkButton* btn, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  state->show_all_files = !state->show_all_files;
  if (state->show_all_files)
    gtk_widget_add_css_class(GTK_WIDGET(btn), "active-mini");
  else
    gtk_widget_remove_css_class(GTK_WIDGET(btn), "active-mini");
  refresh_file_list(state);
  save_settings_to_disk(state);
}
static void on_find_next_clicked(GtkWidget*, gpointer data) {
  find_next(static_cast<IdeState*>(data), false);
}
static void on_find_prev_clicked(GtkWidget*, gpointer data) {
  find_next(static_cast<IdeState*>(data), true);
}
static void on_find_close_clicked(GtkWidget*, gpointer data) {
  toggle_find_bar(static_cast<IdeState*>(data), false, false);
}
static void on_find_activate(GtkWidget*, gpointer data) {
  find_next(static_cast<IdeState*>(data), false);
}
static void zoom_in_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  state->font_pt = std::min(24, state->font_pt + 1);
  update_font_css(state);
  update_gutter_width(state);
  gtk_widget_queue_draw(state->line_gutter);
}
static void zoom_out_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  state->font_pt = std::max(8, state->font_pt - 1);
  update_font_css(state);
  update_gutter_width(state);
  gtk_widget_queue_draw(state->line_gutter);
}

static void on_snippet_btn_clicked(GtkButton*, gpointer data) {
  SnippetCtx* sc = static_cast<SnippetCtx*>(data);
  if (sc->popover) gtk_popover_popdown(GTK_POPOVER(sc->popover));
  if (!sc->state->active_tab) return;
  gtk_text_buffer_begin_user_action(sc->state->active_tab->buffer);
  gtk_text_buffer_insert_at_cursor(sc->state->active_tab->buffer, sc->code, -1);
  gtk_text_buffer_end_user_action(sc->state->active_tab->buffer);
  gtk_widget_grab_focus(sc->state->text_view);
}
static void on_snippet_ctx_free(gpointer data) {
  delete static_cast<SnippetCtx*>(data);
}

static gboolean on_window_close_request(GtkWindow*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  capture_live_window_state(state);
  save_session_to_disk(state);
  save_settings_to_disk(state);
  state->shutting_down = true;
  cancel_chord(state);
  if (state->diag_timer_id) {
    g_source_remove(state->diag_timer_id);
    state->diag_timer_id = 0;
  }
  hide_autocomplete(state);
  if (state->ac_popover) {
    gtk_widget_unparent(state->ac_popover);
    state->ac_popover = nullptr;
  }
  if (state->explorer_ctx_popover) {
    gtk_widget_unparent(state->explorer_ctx_popover);
    state->explorer_ctx_popover = nullptr;
  }
  if (state->highlight_timer_id) {
    g_source_remove(state->highlight_timer_id);
    state->highlight_timer_id = 0;
  }
#ifdef _WIN32
  if (state->win_proc_running && state->win_proc_handle) {
    TerminateProcess(state->win_proc_handle, 1);
  }
#endif
  if (state->running_process) {
    g_subprocess_force_exit(state->running_process);
  }
  return FALSE;
}

// ---------------------------------------------------------------------------
// "Forged Carbon" — %100 Opak, Katmanlı & Yüksek Kontrastlı GTK 4 CSS
// ---------------------------------------------------------------------------

static const char* kStudioCss = R"CSS(
window {
  background-color: #070a10;
  color: #f1f5f9;
}

/* HeaderBar */
headerbar {
  background-image: linear-gradient(to bottom, #0e1420, #080b12);
  border-bottom: 1px solid #1e283b;
  min-height: 50px;
  padding: 0 10px;
  box-shadow: inset 0 1px 0 #1f2a40;
}

.logo-frame {
  background-image: linear-gradient(to bottom, #132533, #0b1822);
  border: 1px solid #1e6078;
  border-radius: 8px;
  padding: 0;
  min-width: 32px;
  min-height: 32px;
  box-shadow: inset 0 1px 0 #267c9b;
}

headerbar windowcontrols button {
  background-image: none;
  background-color: #111827;
  color: #cbd5e1;
  border: 1px solid #1e293b;
  border-radius: 6px;
  padding: 2px 6px;
  min-width: 26px;
  min-height: 26px;
  box-shadow: none;
  text-shadow: none;
}

headerbar windowcontrols button:hover {
  background-image: none;
  background-color: #1e293b;
  color: #f8fafc;
}

.brand-mark-text {
  color: #22d3ee;
  font-family: monospace;
  font-weight: 900;
  font-size: 11px;
}

.brand-olitin {
  color: #f8fafc;
  font-weight: 900;
  font-size: 13px;
  letter-spacing: 0.9px;
}

.brand-studio {
  color: #22d3ee;
  font-weight: 800;
  font-size: 12px;
  letter-spacing: 1px;
}

.brand-ver {
  background-color: #141d2e;
  border: 1px solid #283650;
  border-radius: 999px;
  color: #94a3b8;
  font-size: 9px;
  font-weight: 800;
  padding: 2px 7px;
}

/* Birleşik Araç Kapsülü */
.segmented-group {
  background-color: #0c111c;
  border: 1px solid #222e44;
  border-radius: 9px;
  padding: 2px;
  margin-left: 8px;
}

button.seg-btn,
headerbar button.seg-btn {
  background-image: none;
  background-color: #0c111c;
  border: 1px solid transparent;
  border-radius: 7px;
  color: #cbd5e1;
  font-size: 11px;
  font-weight: 600;
  padding: 5px 10px;
  box-shadow: none;
  text-shadow: none;
}

button.seg-btn:hover,
headerbar button.seg-btn:hover {
  background-image: linear-gradient(to bottom, #1b263b, #141d2e);
  background-color: #1b263b;
  border-color: #2e405f;
  color: #f8fafc;
}

button.seg-btn:active,
headerbar button.seg-btn:active {
  background-image: none;
  background-color: #223049;
}

.seg-sep {
  background-color: #1e283b;
  min-width: 1px;
  margin: 5px 1px;
}

/* Ortadaki Aktif Dosya Komuta Rozeti */
.command-pill {
  background-image: linear-gradient(to bottom, #121928, #0c121e);
  border: 1px solid #25344d;
  border-radius: 8px;
  padding: 4px 14px;
  box-shadow: inset 0 1px 0 #1f2e46;
}

.command-icon {
  color: #22d3ee;
}

.command-text {
  color: #e2e8f0;
  font-family: monospace;
  font-size: 11px;
  font-weight: 700;
}

/* Genel Butonlar (Windows/macOS/Light-Linux beyaz GTK gradyanını tamamen kapatır) */
button,
menubutton > button {
  background-image: none;
  background-color: #141c2b;
  color: #e2e8f0;
  border: 1px solid #26344d;
  border-radius: 7px;
  padding: 5px 10px;
  box-shadow: none;
  text-shadow: none;
  -gtk-icon-shadow: none;
}

button:hover,
menubutton > button:hover {
  background-image: none;
  background-color: #1e2a40;
  border-color: #364b6e;
  color: #f8fafc;
}

button:disabled,
menubutton > button:disabled {
  background-image: none;
  background-color: #0e131e;
  color: #475569;
  border-color: #1b2435;
}

/* Çalıştır / Durdur */
.run-btn {
  background-image: linear-gradient(to bottom, #10b981, #047857);
  color: #ecfdf5;
  border: 1px solid #34d399;
  border-radius: 8px;
  font-weight: 800;
  font-size: 11px;
  padding: 6px 16px;
  box-shadow: inset 0 1px 0 #6ee7b7, 0 2px 6px #03281d;
}

.run-btn:hover {
  background-image: linear-gradient(to bottom, #34d399, #059669);
  border-color: #a7f3d0;
  color: #022c22;
}

.run-btn:disabled {
  background-image: none;
  background-color: #0d2b22;
  color: #4c8370;
  border-color: #164e3d;
  box-shadow: none;
}

.stop-btn {
  background-image: linear-gradient(to bottom, #3b151e, #240d13);
  color: #fda4af;
  border: 1px solid #881337;
  border-radius: 8px;
  font-weight: 700;
  font-size: 11px;
  padding: 6px 12px;
  box-shadow: inset 0 1px 0 #591c2a;
}

.stop-btn:hover {
  background-image: linear-gradient(to bottom, #e11d48, #9f1239);
  border-color: #fda4af;
  color: #fff1f2;
}

.stop-btn:disabled {
  background-image: none;
  background-color: #101520;
  color: #475569;
  border-color: #1d2638;
  box-shadow: none;
}

/* Sol Aktivite Rayı */
.activity-rail {
  background-color: #070a10;
  border-right: 1px solid #1b2435;
  padding: 8px 5px;
}

button.rail-btn,
menubutton.rail-btn > button {
  background-image: none;
  background-color: #070a10;
  border: 1px solid transparent;
  border-left: 3px solid transparent;
  border-radius: 7px;
  color: #7c8da6;
  padding: 8px;
  min-width: 34px;
  min-height: 34px;
  box-shadow: none;
}

button.rail-btn:hover,
menubutton.rail-btn > button:hover {
  background-image: none;
  background-color: #111927;
  color: #e2e8f0;
}

button.rail-btn.active-rail,
menubutton.rail-btn:checked > button {
  background-image: linear-gradient(to right, #102a3b, #0e1726);
  background-color: #102a3b;
  border-left: 3px solid #22d3ee;
  border-top: 1px solid #193a4f;
  border-right: 1px solid #162336;
  border-bottom: 1px solid #162336;
  color: #22d3ee;
}

/* Sol Dosya Gezgini & Proje Kartı */
.sidebar-panel {
  background-color: #0b0f17;
  border-right: 1px solid #1b2435;
}

.project-card {
  background-image: linear-gradient(to bottom, #131b2b, #0e1420);
  border: 1px solid #223047;
  border-radius: 10px;
  margin: 9px 9px 4px 9px;
  padding: 9px 10px;
  box-shadow: inset 0 1px 0 #23334e;
}

.project-card-icon {
  color: #22d3ee;
}

.sidebar-title {
  color: #e2e8f0;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.7px;
}

.count-pill {
  background-color: #0f2938;
  border: 1px solid #1b556e;
  border-radius: 999px;
  color: #22d3ee;
  font-size: 9px;
  font-weight: 800;
  padding: 1px 7px;
}

button.mini-btn,
menubutton.mini-btn > button {
  background-image: none;
  background-color: transparent;
  border: 1px solid transparent;
  color: #8ea1bd;
  padding: 4px;
  border-radius: 6px;
  min-width: 24px;
  min-height: 24px;
  box-shadow: none;
}

button.mini-btn:hover,
menubutton.mini-btn > button:hover {
  background-image: none;
  background-color: #1c283e;
  border-color: #2b3c58;
  color: #f8fafc;
}

button.mini-btn.active-mini {
  background-image: none;
  background-color: #0f2b3a;
  border-color: #1c5f7a;
  color: #22d3ee;
}

entry,
searchentry {
  background-image: none;
  background-color: #070a10;
  color: #e2e8f0;
  border: 1px solid #212e45;
  border-radius: 8px;
  padding: 5px 9px;
  font-size: 11px;
  caret-color: #22d3ee;
  box-shadow: none;
}

entry:focus {
  border-color: #22d3ee;
  background-color: #090d15;
  box-shadow: 0 0 0 2px #0f3646;
}

.file-list {
  background-color: #0b0f17;
}

.file-list row {
  background-color: #0b0f17;
  border: 1px solid #0b0f17;
  color: #cbd5e1;
  border-radius: 7px;
  margin: 2px 8px;
  font-size: 11px;
  font-weight: 600;
}

.file-name {
  color: #e2e8f0;
  font-size: 11px;
  font-weight: 600;
}

.file-list row:hover {
  background-color: #141d2e;
  border-color: #223047;
  color: #f8fafc;
}

.file-list row:selected {
  background-image: linear-gradient(to right, #122c40, #101e30);
  border-color: #1f5575;
  color: #7dd3fc;
}

.fi-oli { color: #22d3ee; }
.fi-code { color: #c084fc; }
.fi-img { color: #fbbf24; }
.fi-gen { color: #64748b; }

.file-size-tag {
  background-color: #121926;
  border-radius: 4px;
  color: #64748b;
  font-family: monospace;
  font-size: 9px;
  padding: 1px 5px;
}

.empty-icon { color: #2d3e59; }
.empty-hint { color: #546580; font-size: 11px; }

/* Yükseltilmiş Sekme Şeridi */
.tab-bar {
  background-color: #070a10;
  border-bottom: 1px solid #1b2435;
  padding-top: 4px;
  padding-left: 6px;
  min-height: 36px;
}

.editor-tab {
  background-color: #0b1019;
  border-top: 2px solid #0b1019;
  border-left: 1px solid #161f2f;
  border-right: 1px solid #161f2f;
  border-radius: 8px 8px 0 0;
  margin-right: 3px;
  padding: 0 5px 0 2px;
}

.editor-tab:hover {
  background-color: #111827;
}

.editor-tab.active-tab {
  background-image: linear-gradient(to bottom, #161f30, #0f141f);
  border-top: 2px solid #22d3ee;
  border-left: 1px solid #26354e;
  border-right: 1px solid #26354e;
}

button.tab-btn {
  background-image: none;
  background-color: transparent;
  border: none;
  color: #8ea1bd;
  font-size: 11px;
  font-weight: 600;
  padding: 6px 6px 7px 9px;
  border-radius: 0;
  box-shadow: none;
}

button.tab-btn:hover { background-image: none; background-color: transparent; color: #e2e8f0; }
.active-tab button.tab-btn { background-image: none; background-color: transparent; color: #f8fafc; font-weight: 700; }
.tab-icon { color: #526480; }
.active-tab .tab-icon { color: #22d3ee; }
.dirty-dot { color: #fbbf24; font-size: 9px; }

button.tab-close {
  background-image: none;
  background-color: transparent;
  border: none;
  color: #7c8da6;
  padding: 3px;
  border-radius: 5px;
  min-width: 19px;
  min-height: 19px;
  box-shadow: none;
}

button.tab-close:hover {
  background-image: none;
  background-color: #283650;
  color: #f8fafc;
}

/* Breadcrumb / Bağlam Şeridi */
.crumb-bar {
  background-color: #0d121c;
  border-bottom: 1px solid #1b2435;
  padding: 3px 10px 3px 12px;
  min-height: 27px;
}

.crumb-proj { color: #7c8da6; font-size: 10px; font-weight: 600; }
.crumb-sep { color: #3a4c69; font-size: 10px; font-weight: 800; }
.crumb-file { color: #e2e8f0; font-family: monospace; font-size: 10px; font-weight: 700; }

button.crumb-chip {
  background-image: none;
  background-color: #131b2a;
  border: 1px solid #223047;
  border-radius: 5px;
  color: #94a3b8;
  font-size: 9px;
  font-weight: 800;
  padding: 2px 7px;
  min-height: 20px;
  box-shadow: none;
}

button.crumb-chip:hover {
  background-image: none;
  background-color: #1c283e;
  border-color: #364b6e;
  color: #f8fafc;
}

button.crumb-chip.active-crumb {
  background-image: none;
  background-color: #0e2a39;
  border-color: #1a5c78;
  color: #22d3ee;
}

.crumb-zoom {
  color: #94a3b8;
  font-family: monospace;
  font-size: 9px;
  font-weight: 700;
  min-width: 30px;
}

/* Satır İçi Arama */
.find-bar {
  background-image: linear-gradient(to bottom, #161f31, #121a29);
  border-bottom: 1px solid #283854;
  padding: 6px 12px;
}

.find-count {
  color: #7dd3fc;
  font-family: monospace;
  font-size: 10px;
  font-weight: 700;
  min-width: 60px;
}

/* Editör Yüzeyi */
textview.code-editor {
  background-color: #0f141f;
  color: #e2e8f0;
  caret-color: #22d3ee;
  font-family: "JetBrains Mono", "Fira Code", "Cascadia Code", "SF Mono", "Menlo", "Consolas", monospace;
}

textview.code-editor text {
  background-color: #0f141f;
  color: #e2e8f0;
}

textview.code-editor text selection {
  background-color: #1e3d63;
  color: #f8fafc;
}

/* Konsol Paneli */
.console-panel {
  background-color: #090c12;
  border-top: 1px solid #1e293d;
}

.console-header {
  background-image: linear-gradient(to bottom, #101724, #0c111b);
  border-bottom: 1px solid #1b2435;
  min-height: 34px;
  padding: 0 8px 0 12px;
}

.console-title {
  color: #e2e8f0;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.9px;
}

textview.console-view {
  background-color: #090c12;
  color: #d1fae5;
  font-family: "JetBrains Mono", "Fira Code", "Cascadia Code", "SF Mono", "Menlo", "Consolas", monospace;
  font-size: 10pt;
}

textview.console-view text {
  background-color: #090c12;
  color: #d1fae5;
}

.meta-badge {
  border-radius: 999px;
  font-size: 9px;
  font-weight: 800;
  padding: 2px 9px;
  letter-spacing: 0.5px;
}

.meta-idle { background-color: #151d2b; color: #94a3b8; border: 1px solid #26344d; }
.meta-ok   { background-color: #062b1f; color: #34d399; border: 1px solid #059669; }
.meta-warn { background-color: #302206; color: #fbbf24; border: 1px solid #b45309; }
.meta-err  { background-color: #340f19; color: #fda4af; border: 1px solid #e11d48; }

/* Alt Durum Çubuğu — Mikro Rozetli */
.status-bar {
  background-color: #070a10;
  border-top: 1px solid #1b2435;
  min-height: 28px;
  padding: 0 10px;
}

.status-text { color: #cbd5e1; font-size: 10px; font-weight: 600; }

.status-pill {
  background-color: #101622;
  border: 1px solid #1d283c;
  border-radius: 5px;
  color: #8295b2;
  font-size: 10px;
  font-weight: 600;
  padding: 1px 7px;
}

.status-runtime {
  background-image: linear-gradient(to bottom, #113548, #0c2635);
  border: 1px solid #1d6b8a;
  border-radius: 5px;
  color: #22d3ee;
  font-size: 9px;
  font-weight: 900;
  padding: 1px 8px;
  letter-spacing: 0.8px;
}

.dot-idle { color: #64748b; }
.dot-run  { color: #f59e0b; }
.dot-ok   { color: #10b981; }
.dot-warn { color: #fbbf24; }
.dot-err  { color: #f43f5e; }

/* Popover */
popover > contents {
  background-color: #131b2a;
  border: 1px solid #2b3c58;
  border-radius: 10px;
  color: #e2e8f0;
  padding: 10px;
  box-shadow: 0 8px 24px #04060a;
}

button.snippet-btn {
  background-image: none;
  background-color: #182235;
  border: 1px solid #26354f;
  color: #e2e8f0;
  font-size: 11px;
  font-weight: 600;
  padding: 7px 12px;
  border-radius: 7px;
  box-shadow: none;
}

button.snippet-btn:hover {
  background-image: none;
  background-color: #142f42;
  border-color: #22d3ee;
  color: #22d3ee;
}

/* Bölme Çizgileri & Kaydırma Çubukları */
paned > separator {
  background-color: #1b2435;
  min-width: 1px;
  min-height: 1px;
}

paned > separator:hover {
  background-color: #22d3ee;
}

scrollbar {
  background-color: #0b0f17;
}

scrollbar slider {
  background-color: #26344d;
  border-radius: 6px;
  min-width: 7px;
  min-height: 7px;
}

scrollbar slider:hover {
  background-color: #3d5478;
}

/* Modal Diyaloglar & Otomatik Tamamlama */
window.studio-dialog {
  background-color: #0d131f;
  color: #f1f5f9;
}

.dialog-sub {
  color: #cbd5e1;
  font-size: 12px;
}

popover.ac-popover > contents {
  background-color: #0f172a;
  border: 1px solid #22d3ee;
  border-radius: 8px;
  padding: 4px;
  box-shadow: 0 8px 24px #020617;
}

.ac-list {
  background-color: transparent;
}

.ac-list row {
  background-color: transparent;
  border-radius: 5px;
  padding: 1px 2px;
}

.ac-list row:selected {
  background-color: #164e63;
}

.ac-kind {
  background-color: #1e293b;
  color: #22d3ee;
  border-radius: 4px;
  font-family: monospace;
  font-size: 9px;
  font-weight: 800;
  padding: 1px 5px;
  min-width: 28px;
}

.ac-label {
  color: #f1f5f9;
  font-family: monospace;
  font-size: 11px;
  font-weight: 600;
}

/* Canlı Sorunlar Paneli & Durum Çubuğu Hata/Uyarı Rozeti */
button.diag-status-btn {
  background-image: none;
  background-color: #101622;
  border: 1px solid #1d283c;
  border-radius: 5px;
  color: #94a3b8;
  font-size: 10px;
  font-weight: 700;
  padding: 1px 8px;
  min-height: 20px;
  box-shadow: none;
}

button.diag-status-btn:hover {
  background-image: none;
  background-color: #1a2438;
  border-color: #364b6e;
  color: #f8fafc;
}

button.diag-status-btn.diag-pill-err {
  background-color: #340f19;
  border-color: #be123c;
  color: #fda4af;
}

button.diag-status-btn.diag-pill-warn {
  background-color: #302206;
  border-color: #b45309;
  color: #fbbf24;
}

.problems-list {
  background-color: #090c12;
}

.problems-list row {
  background-color: #090c12;
  border-bottom: 1px solid #131b29;
  border-radius: 0;
  margin: 0;
}

.problems-list row:hover {
  background-color: #131b2a;
}

switch {
  background-color: #1e293b;
  border: 1px solid #334155;
  border-radius: 999px;
}

switch:checked {
  background-color: #0891b2;
  border-color: #22d3ee;
}

switch slider {
  background-color: #f8fafc;
  border-radius: 999px;
}
)CSS";

// ---------------------------------------------------------------------------
// Uygulama Kurulumu
// ---------------------------------------------------------------------------

static void add_snippet_item(IdeState* state, GtkWidget* box,
                             GtkWidget* popover, const char* label,
                             const char* code) {
  GtkWidget* btn = gtk_button_new_with_label(label);
  gtk_widget_set_halign(btn, GTK_ALIGN_FILL);
  gtk_widget_add_css_class(btn, "snippet-btn");
  SnippetCtx* sc = new SnippetCtx{state, popover, code};
  g_object_set_data_full(G_OBJECT(btn), "snippet_ctx", sc, on_snippet_ctx_free);
  g_signal_connect(btn, "clicked", G_CALLBACK(on_snippet_btn_clicked), sc);
  gtk_box_append(GTK_BOX(box), btn);
}

static GtkWidget* make_seg_sep() {
  GtkWidget* sep = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
  gtk_widget_add_css_class(sep, "seg-sep");
  return sep;
}

static void on_window_size_notify(GObject* w, GParamSpec*, gpointer data) {
  IdeState* st = static_cast<IdeState*>(data);
  if (!st || st->shutting_down) return;
  if (!gtk_window_is_maximized(GTK_WINDOW(w))) {
    int nw = 0;
    int nh = 0;
    gtk_window_get_default_size(GTK_WINDOW(w), &nw, &nh);
    if (nw >= 640) st->win_width = nw;
    if (nh >= 420) st->win_height = nh;
  }
}

static void on_window_maximized_notify(GObject* w, GParamSpec*, gpointer data) {
  IdeState* st = static_cast<IdeState*>(data);
  if (!st || st->shutting_down) return;
  st->win_maximized = (gtk_window_is_maximized(GTK_WINDOW(w)) != FALSE);
}

static void activate(GtkApplication* app, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  GtkWidget* window = gtk_application_window_new(app);
  state->window = window;
  load_settings_from_disk(state);
  load_theme_from_disk(state->theme);

  gtk_window_set_title(GTK_WINDOW(window), "Olitin Studio");
  gtk_window_set_default_size(GTK_WINDOW(window), state->win_width,
                              state->win_height);

  if (GtkSettings* settings = gtk_settings_get_default()) {
    g_object_set(settings, "gtk-application-prefer-dark-theme", TRUE, nullptr);
  }

  GtkCssProvider* css = gtk_css_provider_new();
  load_css(css, kStudioCss);
  gtk_style_context_add_provider_for_display(
      gdk_display_get_default(), GTK_STYLE_PROVIDER(css),
      GTK_STYLE_PROVIDER_PRIORITY_USER);
  g_object_unref(css);

  state->font_css = gtk_css_provider_new();
  gtk_style_context_add_provider_for_display(
      gdk_display_get_default(), GTK_STYLE_PROVIDER(state->font_css),
      GTK_STYLE_PROVIDER_PRIORITY_USER + 1);

  state->theme_css = gtk_css_provider_new();
  gtk_style_context_add_provider_for_display(
      gdk_display_get_default(), GTK_STYLE_PROVIDER(state->theme_css),
      GTK_STYLE_PROVIDER_PRIORITY_USER + 2);

  state->swatch_css = gtk_css_provider_new();
  gtk_style_context_add_provider_for_display(
      gdk_display_get_default(), GTK_STYLE_PROVIDER(state->swatch_css),
      GTK_STYLE_PROVIDER_PRIORITY_USER + 3);

  // HeaderBar
  GtkWidget* header = gtk_header_bar_new();
  gtk_header_bar_set_show_title_buttons(GTK_HEADER_BAR(header), TRUE);
  gtk_window_set_titlebar(GTK_WINDOW(window), header);

  // Sol: Logo (olitin_logo.png otomatik algılanır) + Marka
  GtkWidget* brand = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  gtk_widget_set_valign(brand, GTK_ALIGN_CENTER);
  GtkWidget* logo_frame = gtk_center_box_new();
  gtk_widget_add_css_class(logo_frame, "logo-frame");
  gtk_widget_set_size_request(logo_frame, 32, 32);
  gtk_widget_set_halign(logo_frame, GTK_ALIGN_CENTER);
  gtk_widget_set_valign(logo_frame, GTK_ALIGN_CENTER);

  if (get_olitin_icon_texture(22)) {
    GtkWidget* logo_img = make_olitin_icon_widget(22);
    gtk_center_box_set_center_widget(GTK_CENTER_BOX(logo_frame), logo_img);
  } else {
    GtkWidget* mark = gtk_label_new("<>");
    gtk_widget_add_css_class(mark, "brand-mark-text");
    gtk_center_box_set_center_widget(GTK_CENTER_BOX(logo_frame), mark);
  }

  GtkWidget* brand_olitin = gtk_label_new("OLITIN");
  gtk_widget_add_css_class(brand_olitin, "brand-olitin");
  GtkWidget* brand_studio = gtk_label_new("STUDIO");
  gtk_widget_add_css_class(brand_studio, "brand-studio");
  GtkWidget* brand_ver = gtk_label_new("v0.5.7");
  gtk_widget_add_css_class(brand_ver, "brand-ver");
  gtk_box_append(GTK_BOX(brand), logo_frame);
  gtk_box_append(GTK_BOX(brand), brand_olitin);
  gtk_box_append(GTK_BOX(brand), brand_studio);
  gtk_box_append(GTK_BOX(brand), brand_ver);
  gtk_header_bar_pack_start(GTK_HEADER_BAR(header), brand);

  // Birleşik Dosya Araç Kapsülü
  GtkWidget* seg_group = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_add_css_class(seg_group, "segmented-group");
  GtkWidget* new_btn =
      make_action_btn("document-new-symbolic", "Yeni", "Yeni dosya (Ctrl+N)", "seg-btn");
  GtkWidget* open_btn =
      make_action_btn("document-open-symbolic", "Aç", "Dosya aç (Ctrl+O)", "seg-btn");
  GtkWidget* save_btn =
      make_action_btn("document-save-symbolic", "Kaydet", "Kaydet (Ctrl+S)", "seg-btn");
  GtkWidget* folder_btn =
      make_action_btn("folder-open-symbolic", "Proje", "Klasör aç (Ctrl+O → K)", "seg-btn");
  GtkWidget* theme_btn =
      make_action_btn("applications-graphics-symbolic", "Tema", "Renk Paleti & Tema (Ctrl+P)", "seg-btn");
  state->hdr_new_btn = new_btn;
  state->hdr_open_btn = open_btn;
  state->hdr_save_btn = save_btn;
  state->hdr_folder_btn = folder_btn;
  state->hdr_theme_btn = theme_btn;
  g_signal_connect(theme_btn, "clicked", G_CALLBACK(palette_clicked), state);
  gtk_box_append(GTK_BOX(seg_group), new_btn);
  gtk_box_append(GTK_BOX(seg_group), make_seg_sep());
  gtk_box_append(GTK_BOX(seg_group), open_btn);
  gtk_box_append(GTK_BOX(seg_group), make_seg_sep());
  gtk_box_append(GTK_BOX(seg_group), save_btn);
  gtk_box_append(GTK_BOX(seg_group), make_seg_sep());
  gtk_box_append(GTK_BOX(seg_group), folder_btn);
  gtk_box_append(GTK_BOX(seg_group), make_seg_sep());
  gtk_box_append(GTK_BOX(seg_group), theme_btn);
  gtk_header_bar_pack_start(GTK_HEADER_BAR(header), seg_group);

  // Orta: Komuta Rozeti
  GtkWidget* cmd_pill = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 7);
  gtk_widget_set_valign(cmd_pill, GTK_ALIGN_CENTER);
  gtk_widget_add_css_class(cmd_pill, "command-pill");
  GtkWidget* cmd_icon = make_olitin_icon_widget(15);
  gtk_widget_add_css_class(cmd_icon, "command-icon");
  state->header_file_badge = gtk_label_new("main.oli");
  gtk_widget_add_css_class(state->header_file_badge, "command-text");
  state->header_dirty_dot = gtk_label_new("●");
  gtk_widget_add_css_class(state->header_dirty_dot, "dirty-dot");
  gtk_widget_set_visible(state->header_dirty_dot, FALSE);
  gtk_box_append(GTK_BOX(cmd_pill), cmd_icon);
  gtk_box_append(GTK_BOX(cmd_pill), state->header_file_badge);
  gtk_box_append(GTK_BOX(cmd_pill), state->header_dirty_dot);
  gtk_header_bar_set_title_widget(GTK_HEADER_BAR(header), cmd_pill);

  // Sağ: Çalıştır / Durdur
  state->run_button = make_action_btn("media-playback-start-symbolic",
                                      "Çalıştır", "Çalıştır (F5)", "run-btn");
  state->stop_button = make_action_btn("media-playback-stop-symbolic",
                                       "Durdur", "Durdur (Shift+F5)", "stop-btn");
  gtk_widget_set_valign(state->run_button, GTK_ALIGN_CENTER);
  gtk_widget_set_valign(state->stop_button, GTK_ALIGN_CENTER);
  gtk_widget_set_sensitive(state->stop_button, FALSE);
  gtk_header_bar_pack_end(GTK_HEADER_BAR(header), state->stop_button);
  gtk_header_bar_pack_end(GTK_HEADER_BAR(header), state->run_button);

  g_signal_connect(new_btn, "clicked", G_CALLBACK(new_clicked), state);
  g_signal_connect(open_btn, "clicked", G_CALLBACK(open_clicked), state);
  g_signal_connect(save_btn, "clicked", G_CALLBACK(save_clicked), state);
  g_signal_connect(folder_btn, "clicked", G_CALLBACK(folder_clicked), state);
  g_signal_connect(state->run_button, "clicked", G_CALLBACK(run_clicked), state);
  g_signal_connect(state->stop_button, "clicked", G_CALLBACK(stop_clicked),
                   state);

  // Sol Aktivite Rayı
  GtkWidget* rail = gtk_box_new(GTK_ORIENTATION_VERTICAL, 5);
  gtk_widget_add_css_class(rail, "activity-rail");
  state->rail_files_btn =
      make_icon_button("folder-symbolic", "Gezgini Göster/Gizle (Ctrl+B)");
  state->rail_search_btn =
      make_icon_button("system-search-symbolic", "Kodda Ara (Ctrl+F)");
  state->rail_console_btn =
      make_icon_button("utilities-terminal-symbolic", "Konsol (Ctrl+\" / Ctrl+J)");

  // Şablonlar Popover
  GtkWidget* snippet_menu_btn = gtk_menu_button_new();
  state->rail_snippets_btn = snippet_menu_btn;
  gtk_menu_button_set_has_frame(GTK_MENU_BUTTON(snippet_menu_btn), FALSE);
  gtk_menu_button_set_icon_name(GTK_MENU_BUTTON(snippet_menu_btn),
                                "insert-object-symbolic");
  gtk_widget_set_tooltip_text(snippet_menu_btn, "Olitin Kod Şablonları");
  gtk_widget_add_css_class(snippet_menu_btn, "rail-btn");
  GtkWidget* snippet_popover = gtk_popover_new();
  GtkWidget* snippet_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
  GtkWidget* snippet_title = gtk_label_new("HIZLI ŞABLONLAR");
  state->snippet_title_lbl = snippet_title;
  gtk_widget_add_css_class(snippet_title, "sidebar-title");
  gtk_widget_set_halign(snippet_title, GTK_ALIGN_START);
  gtk_box_append(GTK_BOX(snippet_box), snippet_title);
  add_snippet_item(state, snippet_box, snippet_popover, "Fonksiyon Bloğu",
                   "function selam(isim)\n    print(\"Merhaba \" .. isim)\nend\n");
  add_snippet_item(state, snippet_box, snippet_popover, "Sınıf (Class)",
                   "class Arac\n    function init(self, ad)\n        self.ad = ad\n    end\nend\n");
  add_snippet_item(state, snippet_box, snippet_popover, "Döngü (For)",
                   "for i = 1, 10 do\n    print(i)\nend\n");
  add_snippet_item(state, snippet_box, snippet_popover, "Try / Catch",
                   "try\n    | güvenli blok\ncatch err\n    print(err)\nend\n");
  gtk_popover_set_child(GTK_POPOVER(snippet_popover), snippet_box);
  gtk_menu_button_set_popover(GTK_MENU_BUTTON(snippet_menu_btn),
                              snippet_popover);

  GtkWidget* rail_spacer = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
  gtk_widget_set_vexpand(rail_spacer, TRUE);

  state->rail_minimap_btn =
      make_icon_button("view-grid-symbolic", "Minimap Aç/Kapa (Ctrl+Shift+M)");
  state->rail_wrap_btn =
      make_icon_button("format-text-direction-ltr-symbolic",
                       "Satır Kaydırma (Alt+Z)");
  state->rail_zen_btn =
      make_icon_button("view-fullscreen-symbolic", "Odak Modu (F11)");

  gtk_box_append(GTK_BOX(rail), state->rail_files_btn);
  gtk_box_append(GTK_BOX(rail), state->rail_search_btn);
  gtk_box_append(GTK_BOX(rail), snippet_menu_btn);
  gtk_box_append(GTK_BOX(rail), state->rail_console_btn);
  gtk_box_append(GTK_BOX(rail), rail_spacer);
  state->rail_palette_btn =
      make_icon_button("applications-graphics-symbolic",
                       "Renk Paleti & Tema (Ctrl+P)");
  g_signal_connect(state->rail_palette_btn, "clicked",
                   G_CALLBACK(palette_clicked), state);
  state->rail_settings_btn =
      make_icon_button("emblem-system-symbolic", "Ayarlar (Ctrl+,)");
  g_signal_connect(state->rail_settings_btn, "clicked",
                   G_CALLBACK(settings_clicked), state);
  gtk_box_append(GTK_BOX(rail), state->rail_palette_btn);
  gtk_box_append(GTK_BOX(rail), state->rail_minimap_btn);
  gtk_box_append(GTK_BOX(rail), state->rail_wrap_btn);
  gtk_box_append(GTK_BOX(rail), state->rail_zen_btn);
  gtk_box_append(GTK_BOX(rail), state->rail_settings_btn);

  g_signal_connect(state->rail_files_btn, "clicked",
                   G_CALLBACK(toggle_sidebar_clicked), state);
  g_signal_connect(state->rail_search_btn, "clicked",
                   G_CALLBACK(toggle_search_clicked), state);
  g_signal_connect(state->rail_console_btn, "clicked",
                   G_CALLBACK(toggle_console_clicked), state);
  g_signal_connect(state->rail_minimap_btn, "clicked",
                   G_CALLBACK(toggle_minimap_clicked), state);
  g_signal_connect(state->rail_wrap_btn, "clicked",
                   G_CALLBACK(toggle_wrap_clicked), state);
  g_signal_connect(state->rail_zen_btn, "clicked",
                   G_CALLBACK(toggle_zen_clicked), state);

  // Dosya Gezgini & Proje Kartı
  state->sidebar = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
  gtk_widget_add_css_class(state->sidebar, "sidebar-panel");
  gtk_widget_set_size_request(state->sidebar, 224, -1);

  GtkWidget* proj_card = gtk_box_new(GTK_ORIENTATION_VERTICAL, 7);
  gtk_widget_add_css_class(proj_card, "project-card");

  GtkWidget* proj_top = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 7);
  GtkWidget* proj_ic = gtk_image_new_from_icon_name("folder-symbolic");
  gtk_image_set_pixel_size(GTK_IMAGE(proj_ic), 14);
  gtk_widget_add_css_class(proj_ic, "project-card-icon");
  state->folder_label = gtk_label_new("PROJE AÇILMADI");
  gtk_widget_add_css_class(state->folder_label, "sidebar-title");
  gtk_widget_set_halign(state->folder_label, GTK_ALIGN_START);
  gtk_label_set_ellipsize(GTK_LABEL(state->folder_label), PANGO_ELLIPSIZE_END);
  gtk_widget_set_hexpand(state->folder_label, TRUE);
  state->file_count_label = gtk_label_new("0");
  gtk_widget_add_css_class(state->file_count_label, "count-pill");
  gtk_box_append(GTK_BOX(proj_top), proj_ic);
  gtk_box_append(GTK_BOX(proj_top), state->folder_label);
  gtk_box_append(GTK_BOX(proj_top), state->file_count_label);

  GtkWidget* proj_actions = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 3);
  GtkWidget* add_file_menu = gtk_menu_button_new();
  state->add_file_menu = add_file_menu;
  gtk_menu_button_set_has_frame(GTK_MENU_BUTTON(add_file_menu), FALSE);
  gtk_menu_button_set_icon_name(GTK_MENU_BUTTON(add_file_menu),
                                "document-new-symbolic");
  gtk_widget_set_tooltip_text(add_file_menu, "Yeni Dosya Oluştur");
  gtk_widget_add_css_class(add_file_menu, "mini-btn");
  state->new_file_popover = gtk_popover_new();
  GtkWidget* nf_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 7);
  GtkWidget* nf_title = gtk_label_new("YENİ DOSYA");
  state->nf_title_lbl = nf_title;
  gtk_widget_add_css_class(nf_title, "sidebar-title");
  gtk_widget_set_halign(nf_title, GTK_ALIGN_START);
  state->new_file_entry = gtk_entry_new();
  gtk_entry_set_placeholder_text(GTK_ENTRY(state->new_file_entry), "ornek.oli");
  GtkWidget* nf_ok = gtk_button_new_with_label("Oluştur");
  state->nf_ok_btn = nf_ok;
  gtk_widget_add_css_class(nf_ok, "run-btn");
  gtk_box_append(GTK_BOX(nf_box), nf_title);
  gtk_box_append(GTK_BOX(nf_box), state->new_file_entry);
  gtk_box_append(GTK_BOX(nf_box), nf_ok);
  gtk_popover_set_child(GTK_POPOVER(state->new_file_popover), nf_box);
  gtk_menu_button_set_popover(GTK_MENU_BUTTON(add_file_menu),
                              state->new_file_popover);
  g_signal_connect(state->new_file_entry, "activate",
                   G_CALLBACK(on_create_new_file_confirmed), state);
  g_signal_connect(nf_ok, "clicked", G_CALLBACK(on_create_new_file_confirmed),
                   state);

  state->show_all_button =
      make_icon_button("view-list-symbolic", "Tüm dosyaları göster", "mini-btn");
  GtkWidget* refresh_btn =
      make_icon_button("view-refresh-symbolic", "Listeyi yenile", "mini-btn");
  state->refresh_btn = refresh_btn;
  GtkWidget* pa_spacer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_hexpand(pa_spacer, TRUE);
  GtkWidget* open_folder_mini =
      make_icon_button("folder-open-symbolic", "Klasör seç", "mini-btn");
  state->open_folder_mini = open_folder_mini;
  g_signal_connect(state->show_all_button, "clicked",
                   G_CALLBACK(show_all_toggled), state);
  g_signal_connect(refresh_btn, "clicked", G_CALLBACK(refresh_clicked), state);
  g_signal_connect(open_folder_mini, "clicked", G_CALLBACK(folder_clicked),
                   state);

  state->new_folder_btn =
      make_icon_button("folder-new-symbolic", "Yeni Klasör Oluştur (Ctrl+M)", "mini-btn");
  g_signal_connect(state->new_folder_btn, "clicked",
                   G_CALLBACK(new_folder_clicked), state);
  gtk_box_append(GTK_BOX(proj_actions), add_file_menu);
  gtk_box_append(GTK_BOX(proj_actions), state->new_folder_btn);
  gtk_box_append(GTK_BOX(proj_actions), state->show_all_button);
  gtk_box_append(GTK_BOX(proj_actions), refresh_btn);
  gtk_box_append(GTK_BOX(proj_actions), pa_spacer);
  gtk_box_append(GTK_BOX(proj_actions), open_folder_mini);

  gtk_box_append(GTK_BOX(proj_card), proj_top);
  gtk_box_append(GTK_BOX(proj_card), proj_actions);

  state->file_filter_entry = gtk_search_entry_new();
  gtk_search_entry_set_placeholder_text(
      GTK_SEARCH_ENTRY(state->file_filter_entry), "Dosya filtrele...");
  gtk_widget_set_margin_start(state->file_filter_entry, 9);
  gtk_widget_set_margin_end(state->file_filter_entry, 9);
  gtk_widget_set_margin_top(state->file_filter_entry, 5);
  gtk_widget_set_margin_bottom(state->file_filter_entry, 7);
  g_signal_connect(state->file_filter_entry, "search-changed",
                   G_CALLBACK(file_filter_changed), state);

  state->file_list = gtk_list_box_new();
  gtk_widget_add_css_class(state->file_list, "file-list");
  g_signal_connect(state->file_list, "row-selected",
                   G_CALLBACK(file_row_selected), state);
  GtkGesture* exp_rclick = gtk_gesture_click_new();
  gtk_gesture_single_set_button(GTK_GESTURE_SINGLE(exp_rclick),
                                GDK_BUTTON_SECONDARY);
  g_signal_connect(exp_rclick, "pressed", G_CALLBACK(on_explorer_right_click),
                   state);
  gtk_widget_add_controller(state->file_list, GTK_EVENT_CONTROLLER(exp_rclick));
  GtkWidget* file_scroll = gtk_scrolled_window_new();
  gtk_widget_set_vexpand(file_scroll, TRUE);
  gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(file_scroll),
                                 GTK_POLICY_NEVER, GTK_POLICY_AUTOMATIC);
  gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(file_scroll),
                                state->file_list);

  gtk_box_append(GTK_BOX(state->sidebar), proj_card);
  gtk_box_append(GTK_BOX(state->sidebar), state->file_filter_entry);
  gtk_box_append(GTK_BOX(state->sidebar), file_scroll);

  // Orta Kolon: Sekmeler + Breadcrumb + Find + Editör + Minimap
  GtkWidget* editor_column = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);

  GtkWidget* tab_scroll = gtk_scrolled_window_new();
  gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(tab_scroll),
                                 GTK_POLICY_AUTOMATIC, GTK_POLICY_NEVER);
  gtk_widget_add_css_class(tab_scroll, "tab-bar");
  state->tab_strip = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(tab_scroll),
                                state->tab_strip);
  gtk_box_append(GTK_BOX(editor_column), tab_scroll);

  // Breadcrumb / Bağlam Şeridi
  GtkWidget* crumb_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  gtk_widget_add_css_class(crumb_bar, "crumb-bar");
  state->crumb_project = gtk_label_new("Çalışma Alanı");
  gtk_widget_add_css_class(state->crumb_project, "crumb-proj");
  GtkWidget* c_sep = gtk_label_new("›");
  gtk_widget_add_css_class(c_sep, "crumb-sep");
  state->crumb_file = gtk_label_new("main.oli");
  gtk_widget_add_css_class(state->crumb_file, "crumb-file");

  GtkWidget* crumb_spacer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_hexpand(crumb_spacer, TRUE);

  state->crumb_wrap_btn = gtk_button_new_with_label("WRAP");
  gtk_widget_add_css_class(state->crumb_wrap_btn, "crumb-chip");
  state->crumb_map_btn = gtk_button_new_with_label("MAP");
  gtk_widget_add_css_class(state->crumb_map_btn, "crumb-chip");
  GtkWidget* z_out = gtk_button_new_with_label("−");
  gtk_widget_add_css_class(z_out, "crumb-chip");
  state->crumb_zoom_label = gtk_label_new("11pt");
  gtk_widget_add_css_class(state->crumb_zoom_label, "crumb-zoom");
  gtk_label_set_xalign(GTK_LABEL(state->crumb_zoom_label), 0.5);
  GtkWidget* z_in = gtk_button_new_with_label("+");
  gtk_widget_add_css_class(z_in, "crumb-chip");

  g_signal_connect(state->crumb_wrap_btn, "clicked",
                   G_CALLBACK(toggle_wrap_clicked), state);
  g_signal_connect(state->crumb_map_btn, "clicked",
                   G_CALLBACK(toggle_minimap_clicked), state);
  g_signal_connect(z_out, "clicked", G_CALLBACK(zoom_out_clicked), state);
  g_signal_connect(z_in, "clicked", G_CALLBACK(zoom_in_clicked), state);

  gtk_box_append(GTK_BOX(crumb_bar), state->crumb_project);
  gtk_box_append(GTK_BOX(crumb_bar), c_sep);
  gtk_box_append(GTK_BOX(crumb_bar), state->crumb_file);
  gtk_box_append(GTK_BOX(crumb_bar), crumb_spacer);
  gtk_box_append(GTK_BOX(crumb_bar), state->crumb_wrap_btn);
  gtk_box_append(GTK_BOX(crumb_bar), state->crumb_map_btn);
  gtk_box_append(GTK_BOX(crumb_bar), z_out);
  gtk_box_append(GTK_BOX(crumb_bar), state->crumb_zoom_label);
  gtk_box_append(GTK_BOX(crumb_bar), z_in);
  gtk_box_append(GTK_BOX(editor_column), crumb_bar);

  // Satır İçi Arama & Değiştirme (Ctrl+F / Ctrl+H)
  state->find_bar = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
  gtk_widget_add_css_class(state->find_bar, "find-bar");
  gtk_widget_set_visible(state->find_bar, FALSE);

  GtkWidget* find_row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  state->find_entry = gtk_search_entry_new();
  gtk_search_entry_set_placeholder_text(GTK_SEARCH_ENTRY(state->find_entry),
                                        "Kod içinde ara... (Ctrl+F)");
  gtk_widget_set_hexpand(state->find_entry, TRUE);
  state->find_count_label = gtk_label_new("0 sonuç");
  gtk_widget_add_css_class(state->find_count_label, "find-count");
  GtkWidget* find_prev_btn =
      make_icon_button("go-up-symbolic", "Önceki eşleşme", "mini-btn");
  GtkWidget* find_next_btn =
      make_icon_button("go-down-symbolic", "Sonraki eşleşme", "mini-btn");
  GtkWidget* find_close_btn =
      make_icon_button("window-close-symbolic", "Kapat (Esc)", "mini-btn");
  g_signal_connect(state->find_entry, "search-changed",
                   G_CALLBACK(on_find_query_changed), state);
  g_signal_connect(state->find_entry, "activate", G_CALLBACK(on_find_activate),
                   state);
  g_signal_connect(find_prev_btn, "clicked", G_CALLBACK(on_find_prev_clicked),
                   state);
  g_signal_connect(find_next_btn, "clicked", G_CALLBACK(on_find_next_clicked),
                   state);
  g_signal_connect(find_close_btn, "clicked", G_CALLBACK(on_find_close_clicked),
                   state);
  gtk_box_append(GTK_BOX(find_row), state->find_entry);
  gtk_box_append(GTK_BOX(find_row), state->find_count_label);
  gtk_box_append(GTK_BOX(find_row), find_prev_btn);
  gtk_box_append(GTK_BOX(find_row), find_next_btn);
  gtk_box_append(GTK_BOX(find_row), find_close_btn);

  state->replace_row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  gtk_widget_set_visible(state->replace_row, FALSE);
  state->replace_entry = gtk_entry_new();
  gtk_entry_set_placeholder_text(GTK_ENTRY(state->replace_entry),
                                 "Bununla değiştir... (Ctrl+H)");
  gtk_widget_set_hexpand(state->replace_entry, TRUE);
  GtkWidget* rep_one_btn = gtk_button_new_with_label("Değiştir");
  state->rep_one_btn = rep_one_btn;
  gtk_widget_add_css_class(rep_one_btn, "crumb-chip");
  GtkWidget* rep_all_btn = gtk_button_new_with_label("Tümünü Değiştir");
  state->rep_all_btn = rep_all_btn;
  gtk_widget_add_css_class(rep_all_btn, "crumb-chip");
  g_signal_connect(state->replace_entry, "activate",
                   G_CALLBACK(on_replace_one_clicked), state);
  g_signal_connect(rep_one_btn, "clicked", G_CALLBACK(on_replace_one_clicked),
                   state);
  g_signal_connect(rep_all_btn, "clicked", G_CALLBACK(on_replace_all_clicked),
                   state);
  gtk_box_append(GTK_BOX(state->replace_row), state->replace_entry);
  gtk_box_append(GTK_BOX(state->replace_row), rep_one_btn);
  gtk_box_append(GTK_BOX(state->replace_row), rep_all_btn);

  gtk_box_append(GTK_BOX(state->find_bar), find_row);
  gtk_box_append(GTK_BOX(state->find_bar), state->replace_row);
  gtk_box_append(GTK_BOX(editor_column), state->find_bar);

  // Editör + Gutter + Canlı Minimap
  GtkWidget* code_row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_vexpand(code_row, TRUE);

  state->text_view = gtk_text_view_new();
  gtk_widget_add_css_class(state->text_view, "code-editor");
  gtk_text_view_set_monospace(GTK_TEXT_VIEW(state->text_view), TRUE);
  gtk_text_view_set_wrap_mode(GTK_TEXT_VIEW(state->text_view), GTK_WRAP_NONE);
  gtk_text_view_set_left_margin(GTK_TEXT_VIEW(state->text_view), 14);
  gtk_text_view_set_right_margin(GTK_TEXT_VIEW(state->text_view), 16);
  gtk_text_view_set_top_margin(GTK_TEXT_VIEW(state->text_view), 12);
  gtk_text_view_set_bottom_margin(GTK_TEXT_VIEW(state->text_view), 26);
  gtk_text_view_set_pixels_above_lines(GTK_TEXT_VIEW(state->text_view), 2);
  gtk_text_view_set_pixels_below_lines(GTK_TEXT_VIEW(state->text_view), 2);

  state->line_gutter = gtk_drawing_area_new();
  gtk_drawing_area_set_content_width(GTK_DRAWING_AREA(state->line_gutter), 56);
  gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(state->line_gutter),
                                 gutter_draw_func, state, nullptr);
  gtk_text_view_set_gutter(GTK_TEXT_VIEW(state->text_view),
                           GTK_TEXT_WINDOW_LEFT, state->line_gutter);

  GtkEventController* ed_keys = gtk_event_controller_key_new();
  g_signal_connect(ed_keys, "key-pressed", G_CALLBACK(on_editor_key_pressed),
                   state);
  gtk_widget_add_controller(state->text_view, ed_keys);

  // Otomatik tamamlama Popover (odak çalmaz!)
  state->ac_popover = gtk_popover_new();
  gtk_widget_add_css_class(state->ac_popover, "ac-popover");
  gtk_popover_set_autohide(GTK_POPOVER(state->ac_popover), FALSE);
  gtk_popover_set_has_arrow(GTK_POPOVER(state->ac_popover), FALSE);
  gtk_popover_set_position(GTK_POPOVER(state->ac_popover), GTK_POS_BOTTOM);
  gtk_widget_set_can_focus(state->ac_popover, FALSE);
  gtk_widget_set_parent(state->ac_popover, state->text_view);

  state->ac_list = gtk_list_box_new();
  gtk_widget_add_css_class(state->ac_list, "ac-list");
  gtk_widget_set_can_focus(state->ac_list, FALSE);
  g_signal_connect(state->ac_list, "row-activated",
                   G_CALLBACK(on_ac_row_activated), state);
  GtkWidget* ac_scroll = gtk_scrolled_window_new();
  gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(ac_scroll),
                                 GTK_POLICY_NEVER, GTK_POLICY_AUTOMATIC);
  gtk_scrolled_window_set_max_content_height(GTK_SCROLLED_WINDOW(ac_scroll), 210);
  gtk_scrolled_window_set_propagate_natural_height(GTK_SCROLLED_WINDOW(ac_scroll), TRUE);
  gtk_widget_set_size_request(ac_scroll, 250, -1);
  gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(ac_scroll), state->ac_list);
  gtk_popover_set_child(GTK_POPOVER(state->ac_popover), ac_scroll);

  GtkWidget* editor_scroll = gtk_scrolled_window_new();
  gtk_widget_set_hexpand(editor_scroll, TRUE);
  gtk_widget_set_vexpand(editor_scroll, TRUE);
  gtk_scrolled_window_set_min_content_height(
      GTK_SCROLLED_WINDOW(editor_scroll), 210);
  gtk_widget_set_has_tooltip(state->text_view, TRUE);
  g_signal_connect(state->text_view, "query-tooltip",
                   G_CALLBACK(on_editor_query_tooltip), state);

  GtkEventController* scroll_zoom = gtk_event_controller_scroll_new(
      GTK_EVENT_CONTROLLER_SCROLL_VERTICAL);
  gtk_event_controller_set_propagation_phase(scroll_zoom, GTK_PHASE_CAPTURE);
  g_signal_connect(scroll_zoom, "scroll", G_CALLBACK(on_editor_scroll), state);
  gtk_widget_add_controller(editor_scroll, scroll_zoom);

  gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(editor_scroll),
                                state->text_view);
  GtkAdjustment* vadj =
      gtk_scrollable_get_vadjustment(GTK_SCROLLABLE(state->text_view));
  if (vadj) {
    g_signal_connect(vadj, "value-changed", G_CALLBACK(on_vscroll_changed),
                     state);
  }

  state->minimap_frame = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
  state->minimap = gtk_drawing_area_new();
  gtk_drawing_area_set_content_width(GTK_DRAWING_AREA(state->minimap), 88);
  gtk_widget_set_vexpand(state->minimap, TRUE);
  gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(state->minimap),
                                 minimap_draw_func, state, nullptr);

  GtkGesture* mm_click = gtk_gesture_click_new();
  g_signal_connect(mm_click, "pressed", G_CALLBACK(on_minimap_pressed), state);
  gtk_widget_add_controller(state->minimap, GTK_EVENT_CONTROLLER(mm_click));

  GtkGesture* mm_drag = gtk_gesture_drag_new();
  g_signal_connect(mm_drag, "drag-begin", G_CALLBACK(on_minimap_drag_begin),
                   state);
  g_signal_connect(mm_drag, "drag-update", G_CALLBACK(on_minimap_drag_update),
                   state);
  gtk_widget_add_controller(state->minimap, GTK_EVENT_CONTROLLER(mm_drag));

  gtk_box_append(GTK_BOX(state->minimap_frame), state->minimap);

  gtk_box_append(GTK_BOX(code_row), editor_scroll);
  gtk_box_append(GTK_BOX(code_row), state->minimap_frame);
  gtk_box_append(GTK_BOX(editor_column), code_row);

  // Konsol Kartı
  state->console_panel = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
  gtk_widget_add_css_class(state->console_panel, "console-panel");

  GtkWidget* console_header = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  gtk_widget_add_css_class(console_header, "console-header");
  state->console_dot = gtk_label_new("●");
  gtk_widget_add_css_class(state->console_dot, "dot-idle");

  state->console_tab_btn = gtk_button_new_with_label("TERMİNAL");
  gtk_widget_add_css_class(state->console_tab_btn, "crumb-chip");
  gtk_widget_add_css_class(state->console_tab_btn, "active-crumb");
  g_signal_connect(state->console_tab_btn, "clicked",
                   G_CALLBACK(on_console_tab_clicked), state);

  state->problems_tab_btn = gtk_button_new();
  gtk_widget_add_css_class(state->problems_tab_btn, "crumb-chip");
  GtkWidget* prob_inner = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 5);
  GtkWidget* prob_lbl = gtk_label_new("SORUNLAR");
  state->problems_badge = gtk_label_new("0");
  gtk_widget_add_css_class(state->problems_badge, "count-pill");
  gtk_widget_set_visible(state->problems_badge, FALSE);
  gtk_box_append(GTK_BOX(prob_inner), prob_lbl);
  gtk_box_append(GTK_BOX(prob_inner), state->problems_badge);
  gtk_button_set_child(GTK_BUTTON(state->problems_tab_btn), prob_inner);
  g_signal_connect(state->problems_tab_btn, "clicked",
                   G_CALLBACK(on_problems_tab_clicked), state);

  state->exec_meta_badge = gtk_label_new("");
  gtk_widget_add_css_class(state->exec_meta_badge, "meta-badge");
  gtk_widget_add_css_class(state->exec_meta_badge, "meta-idle");
  gtk_widget_set_visible(state->exec_meta_badge, FALSE);

  GtkWidget* console_spacer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_hexpand(console_spacer, TRUE);
  GtkWidget* copy_btn =
      make_icon_button("edit-copy-symbolic", "Çıktıyı kopyala", "mini-btn");
  GtkWidget* clear_btn =
      make_icon_button("edit-clear-symbolic", "Konsolu temizle", "mini-btn");
  GtkWidget* hide_console_btn =
      make_icon_button("window-close-symbolic", "Konsolu gizle", "mini-btn");
  state->copy_out_btn = copy_btn;
  state->clear_out_btn = clear_btn;
  state->hide_console_btn = hide_console_btn;
  g_signal_connect(copy_btn, "clicked", G_CALLBACK(copy_output_clicked), state);
  g_signal_connect(clear_btn, "clicked", G_CALLBACK(clear_output_clicked),
                   state);
  g_signal_connect(hide_console_btn, "clicked",
                   G_CALLBACK(toggle_console_clicked), state);

  gtk_box_append(GTK_BOX(console_header), state->console_dot);
  gtk_box_append(GTK_BOX(console_header), state->console_tab_btn);
  gtk_box_append(GTK_BOX(console_header), state->problems_tab_btn);
  gtk_box_append(GTK_BOX(console_header), state->exec_meta_badge);
  gtk_box_append(GTK_BOX(console_header), console_spacer);
  gtk_box_append(GTK_BOX(console_header), copy_btn);
  gtk_box_append(GTK_BOX(console_header), clear_btn);
  gtk_box_append(GTK_BOX(console_header), hide_console_btn);

  state->output_view = gtk_text_view_new();
  gtk_widget_add_css_class(state->output_view, "console-view");
  gtk_text_view_set_monospace(GTK_TEXT_VIEW(state->output_view), TRUE);
  gtk_text_view_set_editable(GTK_TEXT_VIEW(state->output_view), FALSE);
  gtk_text_view_set_wrap_mode(GTK_TEXT_VIEW(state->output_view),
                              GTK_WRAP_WORD_CHAR);
  gtk_text_view_set_left_margin(GTK_TEXT_VIEW(state->output_view), 14);
  gtk_text_view_set_right_margin(GTK_TEXT_VIEW(state->output_view), 14);
  gtk_text_view_set_top_margin(GTK_TEXT_VIEW(state->output_view), 10);
  gtk_text_view_set_bottom_margin(GTK_TEXT_VIEW(state->output_view), 10);
  setup_output_tags(gtk_text_view_get_buffer(GTK_TEXT_VIEW(state->output_view)));

  GtkWidget* output_scroll = gtk_scrolled_window_new();
  gtk_widget_set_vexpand(output_scroll, TRUE);
  gtk_scrolled_window_set_min_content_height(
      GTK_SCROLLED_WINDOW(output_scroll), 140);
  gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(output_scroll),
                                state->output_view);

  state->problems_list = gtk_list_box_new();
  gtk_widget_add_css_class(state->problems_list, "problems-list");
  g_signal_connect(state->problems_list, "row-activated",
                   G_CALLBACK(on_problem_row_activated), state);
  GtkWidget* prob_scroll = gtk_scrolled_window_new();
  gtk_widget_set_vexpand(prob_scroll, TRUE);
  gtk_scrolled_window_set_min_content_height(GTK_SCROLLED_WINDOW(prob_scroll), 140);
  gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(prob_scroll), state->problems_list);

  state->console_stack = gtk_stack_new();
  gtk_stack_add_named(GTK_STACK(state->console_stack), output_scroll, "terminal");
  gtk_stack_add_named(GTK_STACK(state->console_stack), prob_scroll, "problems");
  gtk_stack_set_visible_child_name(GTK_STACK(state->console_stack), "terminal");

  gtk_box_append(GTK_BOX(state->console_panel), console_header);
  gtk_box_append(GTK_BOX(state->console_panel), state->console_stack);

  // Paneller
  state->center_paned = gtk_paned_new(GTK_ORIENTATION_VERTICAL);
  gtk_paned_set_position(GTK_PANED(state->center_paned), state->console_paned_pos);
  gtk_paned_set_wide_handle(GTK_PANED(state->center_paned), FALSE);
  gtk_paned_set_start_child(GTK_PANED(state->center_paned), editor_column);
  gtk_paned_set_end_child(GTK_PANED(state->center_paned), state->console_panel);
  gtk_paned_set_shrink_start_child(GTK_PANED(state->center_paned), FALSE);
  gtk_paned_set_shrink_end_child(GTK_PANED(state->center_paned), FALSE);

  state->main_paned = gtk_paned_new(GTK_ORIENTATION_HORIZONTAL);
  gtk_paned_set_position(GTK_PANED(state->main_paned), state->sidebar_paned_pos);
  gtk_paned_set_wide_handle(GTK_PANED(state->main_paned), FALSE);
  gtk_paned_set_start_child(GTK_PANED(state->main_paned), state->sidebar);
  gtk_paned_set_end_child(GTK_PANED(state->main_paned), state->center_paned);
  gtk_paned_set_shrink_start_child(GTK_PANED(state->main_paned), FALSE);
  gtk_widget_set_hexpand(state->main_paned, TRUE);
  gtk_widget_set_vexpand(state->main_paned, TRUE);

  GtkWidget* workspace = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_vexpand(workspace, TRUE);
  gtk_box_append(GTK_BOX(workspace), rail);
  gtk_box_append(GTK_BOX(workspace), state->main_paned);

  // Mikro Rozetli Durum Çubuğu
  GtkWidget* status_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  gtk_widget_add_css_class(status_bar, "status-bar");
  state->status_dot = gtk_label_new("●");
  gtk_widget_add_css_class(state->status_dot, "dot-idle");
  state->status_label = gtk_label_new("Olitin Studio • Hazır");
  gtk_widget_add_css_class(state->status_label, "status-text");

  GtkWidget* status_spacer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_hexpand(status_spacer, TRUE);

  state->cursor_label = gtk_label_new("Satır 1, Sütun 1");
  gtk_widget_add_css_class(state->cursor_label, "status-pill");
  state->lines_label = gtk_label_new("1 satır");
  gtk_widget_add_css_class(state->lines_label, "status-pill");
  state->zoom_label = gtk_label_new("11pt");
  gtk_widget_add_css_class(state->zoom_label, "status-pill");
  state->diag_status_btn = gtk_button_new();
  gtk_widget_add_css_class(state->diag_status_btn, "diag-status-btn");
  state->diag_status_label = gtk_label_new("⊗ 0   ⚠ 0");
  gtk_button_set_child(GTK_BUTTON(state->diag_status_btn), state->diag_status_label);
  g_signal_connect(state->diag_status_btn, "clicked",
                   G_CALLBACK(on_diag_status_clicked), state);

  GtkWidget* indent_badge = gtk_label_new("4 Boşluk");
  gtk_widget_add_css_class(indent_badge, "status-pill");
  state->indent_badge = indent_badge;
  GtkWidget* encoding_badge = gtk_label_new("UTF-8");
  gtk_widget_add_css_class(encoding_badge, "status-pill");
  GtkWidget* runtime_badge = gtk_label_new("OLITIN");
  gtk_widget_add_css_class(runtime_badge, "status-runtime");

  gtk_box_append(GTK_BOX(status_bar), state->status_dot);
  gtk_box_append(GTK_BOX(status_bar), state->status_label);
  gtk_box_append(GTK_BOX(status_bar), state->diag_status_btn);
  gtk_box_append(GTK_BOX(status_bar), status_spacer);
  gtk_box_append(GTK_BOX(status_bar), state->cursor_label);
  gtk_box_append(GTK_BOX(status_bar), state->lines_label);
  gtk_box_append(GTK_BOX(status_bar), state->zoom_label);
  gtk_box_append(GTK_BOX(status_bar), indent_badge);
  gtk_box_append(GTK_BOX(status_bar), encoding_badge);
  gtk_box_append(GTK_BOX(status_bar), runtime_badge);

  GtkWidget* root = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
  gtk_box_append(GTK_BOX(root), workspace);
  gtk_box_append(GTK_BOX(root), status_bar);
  gtk_window_set_child(GTK_WINDOW(window), root);

  GtkEventController* win_keys = gtk_event_controller_key_new();
  gtk_event_controller_set_propagation_phase(win_keys, GTK_PHASE_CAPTURE);
  g_signal_connect(win_keys, "key-pressed", G_CALLBACK(on_window_key_pressed),
                   state);
  gtk_widget_add_controller(window, win_keys);
  g_signal_connect(window, "close-request", G_CALLBACK(on_window_close_request),
                   state);
  g_signal_connect(window, "notify::is-active",
                   G_CALLBACK(+[](GObject* w, GParamSpec*, gpointer data) {
                     IdeState* st = static_cast<IdeState*>(data);
                     if (!st || st->shutting_down) return;
                     if (gtk_window_is_active(GTK_WINDOW(w)) && st->active_tab) {
                       reload_tab_from_disk_if_changed(st, st->active_tab);
                     }
                   }),
                   state);

  update_font_css(state);
  apply_theme_all(state);
  apply_panel_states(state);
  apply_language_ui(state);

  bool restored = restore_session_from_disk(state);
  if (!restored) {
    refresh_file_list(state);
    const char* welcome =
        "| Olitin Studio — toplama örneği\n"
        "| F5 ile çalıştır. Olitin sözdizimi: function, for, end.\n\n"
        "function listeToplami(sayilar)\n"
        "    local variable toplam = 0\n"
        "    for sayi in sayilar do\n"
        "        toplam += sayi\n"
        "    end\n"
        "    return toplam\n"
        "end\n\n"
        "variable sabahSatislari = {120, 85, 210, 45}\n"
        "variable ogleSatislari = {300, 125, 90}\n\n"
        "variable sabahToplami = listeToplami(sabahSatislari)\n"
        "variable ogleToplami = listeToplami(ogleSatislari)\n"
        "variable genelToplam = sabahToplami + ogleToplami\n\n"
        "print(\"Sabah toplamı: \" .. sabahToplami)\n"
        "print(\"Öğle toplamı: \" .. ogleToplami)\n"
        "print(\"Genel toplam: \" .. genelToplam)\n";
    EditorTab* initial = create_tab(state, nullptr, "main.oli", welcome, false);
    switch_to_tab(state, initial);
  }
  set_output(state,
             tr(state,
                "❯ Olitin Studio (Olitin v0.5.7) hazır.\nÇalıştırmak için F5 tuşuna bas.\n",
                "❯ Olitin Studio (Olitin v0.5.7) ready.\nPress F5 to run.\n"),
             "meta");
  if (state->show_all_files && state->show_all_button) {
    gtk_widget_add_css_class(state->show_all_button, "active-mini");
  }
  if (state->showing_problems && state->console_stack && state->console_tab_btn && state->problems_tab_btn) {
    gtk_stack_set_visible_child_name(GTK_STACK(state->console_stack), "problems");
    gtk_widget_remove_css_class(state->console_tab_btn, "active-crumb");
    gtk_widget_add_css_class(state->problems_tab_btn, "active-crumb");
  }
  apply_language_ui(state);

  // Track unmaximized window size live so resizing then maximizing still remembers the windowed resolution
  g_signal_connect(window, "notify::default-width",
                   G_CALLBACK(on_window_size_notify), state);
  g_signal_connect(window, "notify::default-height",
                   G_CALLBACK(on_window_size_notify), state);
  g_signal_connect(window, "notify::maximized",
                   G_CALLBACK(on_window_maximized_notify), state);

  gtk_window_present(GTK_WINDOW(window));
  if (state->win_maximized) {
    gtk_window_maximize(GTK_WINDOW(window));
  }
}

static void on_app_open(GApplication* app, GFile** files, gint n_files,
                        const gchar*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (!state->window) {
    activate(GTK_APPLICATION(app), state);
  }
  for (gint i = 0; i < n_files; ++i) {
    char* path = g_file_get_path(files[i]);
    if (!path) continue;
    if (g_file_test(path, G_FILE_TEST_IS_DIR)) {
      request_open_folder_path(state, std::string(path));
    } else if (g_file_test(path, G_FILE_TEST_IS_REGULAR)) {
      open_file(state, path);
      if (!state->project_folder) {
        state->project_folder = g_path_get_dirname(path);
        refresh_file_list(state);
        update_breadcrumbs(state);
      }
      save_session_to_disk(state);
    }
    g_free(path);
  }
  if (state->window) {
    gtk_window_present(GTK_WINDOW(state->window));
  }
}

int main(int argc, char** argv) {
  IdeState state;
  GtkApplication* app =
      gtk_application_new("com.olitin.Studio", G_APPLICATION_HANDLES_OPEN);
  g_signal_connect(app, "activate", G_CALLBACK(activate), &state);
  g_signal_connect(app, "open", G_CALLBACK(on_app_open), &state);
  int status = g_application_run(G_APPLICATION(app), argc, argv);

  if (state.diag_timer_id) {
    g_source_remove(state.diag_timer_id);
    state.diag_timer_id = 0;
  }
  if (state.highlight_timer_id) {
    g_source_remove(state.highlight_timer_id);
    state.highlight_timer_id = 0;
  }
  for (EditorTab* tab : state.tabs) {
    g_free(tab->file_path);
    g_free(tab->display_name);
    g_clear_object(&tab->buffer);
    delete tab;
  }
  state.tabs.clear();
  g_free(state.project_folder);
  g_clear_object(&state.running_process);
  g_clear_object(&state.font_css);
  g_clear_object(&state.theme_css);
  g_clear_object(&state.swatch_css);
  g_object_unref(app);
  return status;
}