#include <gtk/gtk.h>
#include <sys/stat.h>

#include <algorithm>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

struct MinimapSeg {
  int start_col = 0;
  int len = 0;
  uint8_t kind = 0;  // 0=plain 1=kw 2=builtin 3=func 4=type 5=str 6=comment 7=num 8=op
};

struct EditorTab {
  char* file_path = nullptr;
  char* display_name = nullptr;
  GtkTextBuffer* buffer = nullptr;
  bool dirty = false;
  std::vector<std::vector<MinimapSeg>> minimap_lines;
  std::vector<bool> block_lines;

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
};

struct SnippetCtx {
  IdeState* state = nullptr;
  GtkWidget* popover = nullptr;
  const char* code = nullptr;
};

static const char* const kSyntaxTags[] = {
    "keyword", "builtin", "func", "type", "string",
    "comment", "number",  "op",   "bracket", nullptr};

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
    "or",       "not",     "do",         "then",      nullptr};

static const char* const kOlitinBuiltins[] = {
    "print",     "input",       "richPrint",   "richInput", "richFormat",
    "wait",      "type",        "isinstance",  "tostring",  "toint",
    "tofloat",   "tobool",      "len",         "pairs",     "ipairs",
    "range",     "error",       "require",     "math",      "table",
    "string",    "color",       "Color3",      "io",        "task",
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

static std::string find_logo_path() {
  if (g_file_test("olitin_logo.png", G_FILE_TEST_IS_REGULAR)) {
    return "olitin_logo.png";
  }
  GError* err = nullptr;
  char* exe = g_file_read_link("/proc/self/exe", &err);
  g_clear_error(&err);
  if (exe) {
    char* dir = g_path_get_dirname(exe);
    char* candidate1 = g_build_filename(dir, "olitin_logo.png", nullptr);
    char* candidate2 = g_build_filename(dir, "..", "olitin_logo.png", nullptr);
    std::string found;
    if (g_file_test(candidate1, G_FILE_TEST_IS_REGULAR)) {
      found = candidate1;
    } else if (g_file_test(candidate2, G_FILE_TEST_IS_REGULAR)) {
      found = candidate2;
    }
    g_free(candidate1);
    g_free(candidate2);
    g_free(dir);
    g_free(exe);
    return found;
  }
  return "";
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
  gtk_text_buffer_create_tag(buffer, "meta", "foreground", "#94a3b8", nullptr);
  gtk_text_buffer_create_tag(buffer, "ok", "foreground", "#34d399", "weight",
                             PANGO_WEIGHT_BOLD, nullptr);
}

static void append_output(IdeState* state, const std::string& text,
                          const char* tag_name = "stdout") {
  if (!state || state->shutting_down) return;
  GtkTextBuffer* buffer =
      gtk_text_view_get_buffer(GTK_TEXT_VIEW(state->output_view));
  GtkTextIter end;
  gtk_text_buffer_get_end_iter(buffer, &end);
  gchar* valid = g_utf8_make_valid(text.c_str(), -1);
  if (tag_name) {
    gtk_text_buffer_insert_with_tags_by_name(buffer, &end, valid, -1, tag_name,
                                             nullptr);
  } else {
    gtk_text_buffer_insert(buffer, &end, valid, -1);
  }
  g_free(valid);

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

static void update_breadcrumbs(IdeState* state) {
  if (!state || state->shutting_down) return;
  if (state->project_folder) {
    char* base = g_path_get_basename(state->project_folder);
    gtk_label_set_text(GTK_LABEL(state->crumb_project),
                       base ? base : state->project_folder);
    g_free(base);
  } else {
    gtk_label_set_text(GTK_LABEL(state->crumb_project), "Çalışma Alanı");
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

static void setup_syntax_tags(GtkTextBuffer* buffer) {
  gtk_text_buffer_create_tag(buffer, "current_line", "paragraph-background",
                             "#161f30", nullptr);
  gtk_text_buffer_create_tag(buffer, "search_hit", "background", "#5c3b09",
                             "foreground", "#fde68a", nullptr);
  gtk_text_buffer_create_tag(buffer, "keyword", "foreground", "#c792ea",
                             "weight", PANGO_WEIGHT_BOLD, nullptr);
  gtk_text_buffer_create_tag(buffer, "builtin", "foreground", "#22d3ee",
                             nullptr);
  gtk_text_buffer_create_tag(buffer, "func", "foreground", "#60a5fa", nullptr);
  gtk_text_buffer_create_tag(buffer, "type", "foreground", "#fbbf24", nullptr);
  gtk_text_buffer_create_tag(buffer, "string", "foreground", "#4ade80", nullptr);
  gtk_text_buffer_create_tag(buffer, "comment", "foreground", "#64748b", "style",
                             PANGO_STYLE_ITALIC, nullptr);
  gtk_text_buffer_create_tag(buffer, "number", "foreground", "#fb923c", nullptr);
  gtk_text_buffer_create_tag(buffer, "op", "foreground", "#f472b6", nullptr);
  gtk_text_buffer_create_tag(buffer, "bracket", "foreground", "#94a3b8",
                             nullptr);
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
  g_snprintf(buf, sizeof(buf), "Satır %d, Sütun %d", line, col);
  gtk_label_set_text(GTK_LABEL(state->cursor_label), buf);

  g_snprintf(buf, sizeof(buf), "%d satır", total_lines);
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

    // Olitin yorum satırı: "| ..."
    if (*p == '|' && p[1] == ' ') {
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
      }
      int len = static_cast<int>(num_end - p);
      apply_span("number", p, num_end);
      push_seg(cur_line, cur_col, len, 7);
      cur_col += len;
      p = num_end;
      line_first_word_seen = true;
      continue;
    }

    // Operatörler
    if ((*p == '.' && p[1] == '.') || is_operator_char(*p)) {
      const gchar* op_end = p + 1;
      if ((*p == '.' && p[1] == '.') ||
          (*op_end == '=' && (*p == '=' || *p == '~' || *p == '!' || *p == '<' || *p == '>')) ||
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
  if (state->highlight_timer_id) g_source_remove(state->highlight_timer_id);
  state->highlight_timer_id = g_timeout_add(35, highlight_timeout_cb, state);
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

      // Blok başlangıç göstergesi (function, class, if, for...)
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

static void switch_to_tab(IdeState* state, EditorTab* tab) {
  if (!tab || state->shutting_down) return;
  state->switching_tab = true;
  state->active_tab = tab;
  gtk_text_view_set_buffer(GTK_TEXT_VIEW(state->text_view), tab->buffer);
  state->switching_tab = false;

  refresh_all_tabs(state);
  rehighlight_tab(state, tab);
  update_cursor_ui(state);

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

static void on_buffer_changed(GtkTextBuffer* buffer, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (state->shutting_down || state->switching_tab) return;
  for (EditorTab* tab : state->tabs) {
    if (tab->buffer == buffer) {
      if (!tab->dirty) {
        tab->dirty = true;
        update_tab_visuals(state, tab);
      }
      break;
    }
  }
  if (state->active_tab && state->active_tab->buffer == buffer) {
    schedule_rehighlight(state);
    update_cursor_ui(state);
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

static void on_tab_close_clicked(GtkButton*, gpointer data) {
  EditorTab* tab = static_cast<EditorTab*>(data);
  IdeState* state = static_cast<IdeState*>(
      g_object_get_data(G_OBJECT(tab->close_button), "ide_state"));
  if (state) close_tab(state, tab);
}

static EditorTab* create_tab(IdeState* state, const char* file_path,
                             const char* title, const char* content,
                             bool mark_dirty) {
  EditorTab* tab = new EditorTab();
  tab->file_path = file_path ? g_strdup(file_path) : nullptr;
  tab->display_name = g_strdup(title ? title : "yeni.oli");
  tab->dirty = mark_dirty;

  tab->buffer = gtk_text_buffer_new(nullptr);
  gtk_text_buffer_set_enable_undo(tab->buffer, TRUE);
  setup_syntax_tags(tab->buffer);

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
  GtkWidget* ficon = gtk_image_new_from_icon_name("text-x-script-symbolic");
  gtk_image_set_pixel_size(GTK_IMAGE(ficon), 13);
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
  gtk_widget_set_tooltip_text(tab->close_button, "Sekmeyi kapat (Ctrl+W)");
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
  tab->dirty = false;
  update_tab_visuals(state, tab);
  if (state->project_folder) refresh_file_list(state);

  std::string msg = "Kaydedildi • ";
  msg += tab->display_name;
  set_status(state, msg.c_str(), "dot-ok");
  return true;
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
      if (save_tab(state, ctx->tab, path) && ctx->run_after) {
        run_project(state);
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
                             bool run_after = false) {
  if (!tab) return;
  GtkFileDialog* dialog = gtk_file_dialog_new();
  gtk_file_dialog_set_title(dialog, "Olitin dosyasını kaydet");
  gtk_file_dialog_set_initial_name(
      dialog, tab->display_name ? tab->display_name : "main.oli");
  gtk_file_dialog_save(dialog, GTK_WINDOW(state->window), nullptr,
                       save_async_done,
                       new SaveDialogContext{state, tab, run_after});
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

static void file_row_selected(GtkListBox*, GtkListBoxRow* row, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  if (state->refreshing_files || !row) return;
  const char* path =
      static_cast<const char*>(g_object_get_data(G_OBJECT(row), "path"));
  if (path) open_file(state, path);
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

  GDir* dir = g_dir_open(state->project_folder, 0, nullptr);
  if (!dir) {
    gtk_label_set_text(GTK_LABEL(state->file_count_label), "0");
    state->refreshing_files = false;
    return;
  }

  std::string filter =
      to_lower_copy(gtk_editable_get_text(GTK_EDITABLE(state->file_filter_entry)));
  struct FileEntry {
    std::string name;
    std::string full_path;
    uint64_t size = 0;
  };
  std::vector<FileEntry> entries;
  const char* name;
  while ((name = g_dir_read_name(dir)) != nullptr) {
    char* full = g_build_filename(state->project_folder, name, nullptr);
    struct stat st{};
    bool ok = (stat(full, &st) == 0 && S_ISREG(st.st_mode));
    if (ok && is_supported_source_file(name, state->show_all_files) &&
        (filter.empty() ||
         to_lower_copy(name).find(filter) != std::string::npos)) {
      entries.push_back({name, full, static_cast<uint64_t>(st.st_size)});
    }
    g_free(full);
  }
  g_dir_close(dir);

  std::sort(entries.begin(), entries.end(),
            [](const FileEntry& a, const FileEntry& b) {
              return a.name < b.name;
            });

  std::string count_str = std::to_string(entries.size());
  gtk_label_set_text(GTK_LABEL(state->file_count_label), count_str.c_str());

  if (entries.empty()) {
    GtkWidget* row = gtk_list_box_row_new();
    gtk_list_box_row_set_selectable(GTK_LIST_BOX_ROW(row), FALSE);
    GtkWidget* label = gtk_label_new(filter.empty() ? "Kaynak dosya yok"
                                                    : "Eşleşen dosya yok");
    gtk_widget_add_css_class(label, "empty-hint");
    gtk_widget_set_margin_top(label, 20);
    gtk_widget_set_margin_bottom(label, 20);
    gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row), label);
    gtk_list_box_append(GTK_LIST_BOX(state->file_list), row);
    state->refreshing_files = false;
    return;
  }

  for (const FileEntry& entry : entries) {
    GtkWidget* row = gtk_list_box_row_new();
    GtkWidget* box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_widget_set_margin_start(box, 10);
    gtk_widget_set_margin_end(box, 10);
    gtk_widget_set_margin_top(box, 7);
    gtk_widget_set_margin_bottom(box, 7);

    const char* ic_css = "fi-gen";
    GtkWidget* icon =
        gtk_image_new_from_icon_name(icon_for_file(entry.name.c_str(), ic_css));
    gtk_image_set_pixel_size(GTK_IMAGE(icon), 14);
    gtk_widget_add_css_class(icon, ic_css);

    gchar* valid_name = g_utf8_make_valid(entry.name.c_str(), -1);
    GtkWidget* label = gtk_label_new(valid_name);
    g_free(valid_name);
    gtk_widget_set_halign(label, GTK_ALIGN_START);
    gtk_label_set_xalign(GTK_LABEL(label), 0.0f);
    gtk_widget_set_hexpand(label, TRUE);
    gtk_label_set_single_line_mode(GTK_LABEL(label), TRUE);
    gtk_label_set_ellipsize(GTK_LABEL(label), PANGO_ELLIPSIZE_END);
    gtk_widget_add_css_class(label, "file-name");

    std::string sz_str = format_compact_bytes(entry.size);
    GtkWidget* size_lbl = gtk_label_new(sz_str.c_str());
    gtk_widget_add_css_class(size_lbl, "file-size-tag");

    gtk_box_append(GTK_BOX(box), icon);
    gtk_box_append(GTK_BOX(box), label);
    gtk_box_append(GTK_BOX(box), size_lbl);
    gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row), box);
    g_object_set_data_full(G_OBJECT(row), "path",
                           g_strdup(entry.full_path.c_str()), g_free);
    gtk_list_box_append(GTK_LIST_BOX(state->file_list), row);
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
      g_free(state->project_folder);
      state->project_folder = g_strdup(path);
      char* base = g_path_get_basename(path);
      std::string msg = "Proje • ";
      msg += base ? base : path;
      set_status(state, msg.c_str(), "dot-idle");
      g_free(base);
      g_free(path);
      refresh_file_list(state);
      update_breadcrumbs(state);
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

  char* full = g_build_filename(state->project_folder, raw.c_str(), nullptr);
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

static void start_olitin(IdeState* state, const char* file_path,
                         const char* working_directory,
                         const char* import_path) {
  ensure_console_visible(state);

  GSubprocessLauncher* launcher = g_subprocess_launcher_new(
      static_cast<GSubprocessFlags>(G_SUBPROCESS_FLAGS_STDOUT_PIPE |
                                     G_SUBPROCESS_FLAGS_STDERR_PIPE));
  g_subprocess_launcher_set_cwd(launcher, working_directory);
  g_subprocess_launcher_setenv(launcher, "PYTHONUNBUFFERED", "1", TRUE);

  const char* existing_pythonpath = g_getenv("PYTHONPATH");
  std::string pythonpath(import_path ? import_path : "");
  if (existing_pythonpath && *existing_pythonpath) {
    if (!pythonpath.empty()) pythonpath += G_SEARCHPATH_SEPARATOR;
    pythonpath += existing_pythonpath;
  }
  g_subprocess_launcher_setenv(launcher, "PYTHONPATH", pythonpath.c_str(), TRUE);

  GError* error = nullptr;
  GSubprocess* process = g_subprocess_launcher_spawn(
      launcher, &error, "python3", "-m", "olitin", "run", file_path, nullptr);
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

static void run_project(IdeState* state) {
  if (state->running_process || !state->active_tab) return;
  if (!state->active_tab->file_path) {
    show_save_dialog(state, state->active_tab, true);
    return;
  }
  if (!save_tab(state, state->active_tab, state->active_tab->file_path)) return;

  if (!state->project_folder) {
    state->project_folder = g_path_get_dirname(state->active_tab->file_path);
    refresh_file_list(state);
    update_breadcrumbs(state);
  }

  char* import_path = find_olitin_import_path(state->project_folder);
  if (!import_path) {
    char* runtime_path = g_build_filename(
        g_get_user_data_dir(), "olitin-studio", "runtime", "olitin", nullptr);
    import_path = find_olitin_import_path(runtime_path);
    g_free(runtime_path);
    if (!import_path) {
      download_olitin(state, state->active_tab->file_path,
                      state->project_folder);
      return;
    }
  }

  start_olitin(state, state->active_tab->file_path, state->project_folder,
               import_path);
  g_free(import_path);
}

static void stop_project(IdeState* state) {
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

static void toggle_find_bar(IdeState* state, bool force_show = false) {
  bool next = force_show ? true : !gtk_widget_get_visible(state->find_bar);
  gtk_widget_set_visible(state->find_bar, next ? TRUE : FALSE);
  if (next) {
    gtk_widget_add_css_class(state->rail_search_btn, "active-rail");
    gtk_widget_grab_focus(state->find_entry);
    on_find_query_changed(state->find_entry, state);
  } else {
    gtk_widget_remove_css_class(state->rail_search_btn, "active-rail");
    clear_search_hits(state);
    gtk_widget_grab_focus(state->text_view);
  }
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
}

static void toggle_minimap(IdeState* state) {
  state->minimap_visible = !state->minimap_visible;
  apply_panel_states(state);
  if (state->minimap_visible && state->minimap) {
    gtk_widget_queue_draw(state->minimap);
  }
}

static void toggle_wrap(IdeState* state) {
  state->word_wrap = !state->word_wrap;
  apply_panel_states(state);
}

static bool should_indent_after(const std::string& raw_line) {
  std::string t = trim_copy(raw_line);
  if (t.empty()) return false;
  if (t.size() >= 2 && t[0] == '|' && t[1] == ' ') return false;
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

static gboolean on_window_key_pressed(GtkEventControllerKey*, guint keyval,
                                      guint, GdkModifierType mods,
                                      gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  bool ctrl = (mods & GDK_CONTROL_MASK) != 0;
  bool shift = (mods & GDK_SHIFT_MASK) != 0;
  bool alt = (mods & GDK_ALT_MASK) != 0;
  guint lower = gdk_keyval_to_lower(keyval);

  if (keyval == GDK_KEY_F5) {
    if (shift) stop_project(state);
    else run_project(state);
    return TRUE;
  }
  if (keyval == GDK_KEY_F11) {
    toggle_zen_mode(state);
    return TRUE;
  }
  if (alt && lower == GDK_KEY_z) {
    toggle_wrap(state);
    return TRUE;
  }
  if (keyval == GDK_KEY_Escape && gtk_widget_get_visible(state->find_bar)) {
    toggle_find_bar(state, false);
    return TRUE;
  }
  if (!ctrl) return FALSE;

  if (lower == GDK_KEY_s) {
    if (state->active_tab) {
      if (state->active_tab->file_path)
        save_tab(state, state->active_tab, state->active_tab->file_path);
      else
        show_save_dialog(state, state->active_tab);
    }
    return TRUE;
  }
  if (lower == GDK_KEY_n) {
    char name[64];
    g_snprintf(name, sizeof(name), "yeni_%d.oli", state->untitled_counter++);
    EditorTab* tab =
        create_tab(state, nullptr, name, "print(\"Merhaba Olitin!\")\n", false);
    switch_to_tab(state, tab);
    return TRUE;
  }
  if (lower == GDK_KEY_o) {
    show_open_dialog(state);
    return TRUE;
  }
  if (lower == GDK_KEY_w) {
    if (state->active_tab) close_tab(state, state->active_tab);
    return TRUE;
  }
  if (lower == GDK_KEY_f) {
    toggle_find_bar(state, true);
    return TRUE;
  }
  if (lower == GDK_KEY_b) {
    state->sidebar_visible = !state->sidebar_visible;
    apply_panel_states(state);
    return TRUE;
  }
  if (lower == GDK_KEY_j) {
    state->console_visible = !state->console_visible;
    apply_panel_states(state);
    return TRUE;
  }
  if (lower == GDK_KEY_m) {
    toggle_minimap(state);
    return TRUE;
  }
  if (keyval == GDK_KEY_plus || keyval == GDK_KEY_equal ||
      keyval == GDK_KEY_KP_Add) {
    state->font_pt = std::min(24, state->font_pt + 1);
    update_font_css(state);
    update_gutter_width(state);
    gtk_widget_queue_draw(state->line_gutter);
    return TRUE;
  }
  if (keyval == GDK_KEY_minus || keyval == GDK_KEY_KP_Subtract) {
    state->font_pt = std::max(8, state->font_pt - 1);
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

  return FALSE;
}

// ---------------------------------------------------------------------------
// UI Callback'leri
// ---------------------------------------------------------------------------

static void new_clicked(GtkWidget*, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  char name[64];
  g_snprintf(name, sizeof(name), "yeni_%d.oli", state->untitled_counter++);
  EditorTab* tab =
      create_tab(state, nullptr, name, "print(\"Merhaba Olitin!\")\n", false);
  switch_to_tab(state, tab);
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
  toggle_find_bar(static_cast<IdeState*>(data), false);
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
}
static void on_find_next_clicked(GtkWidget*, gpointer data) {
  find_next(static_cast<IdeState*>(data), false);
}
static void on_find_prev_clicked(GtkWidget*, gpointer data) {
  find_next(static_cast<IdeState*>(data), true);
}
static void on_find_close_clicked(GtkWidget*, gpointer data) {
  toggle_find_bar(static_cast<IdeState*>(data), false);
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
  state->shutting_down = true;
  if (state->highlight_timer_id) {
    g_source_remove(state->highlight_timer_id);
    state->highlight_timer_id = 0;
  }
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
  padding: 3px;
  min-width: 28px;
  min-height: 28px;
  box-shadow: inset 0 1px 0 #267c9b;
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

.seg-btn {
  background-color: #0c111c;
  border: 1px solid #0c111c;
  border-radius: 7px;
  color: #cbd5e1;
  font-size: 11px;
  font-weight: 600;
  padding: 5px 10px;
  box-shadow: none;
}

.seg-btn:hover {
  background-image: linear-gradient(to bottom, #1b263b, #141d2e);
  border-color: #2e405f;
  color: #f8fafc;
}

.seg-btn:active {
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

/* Genel Butonlar */
button {
  background-color: #141c2b;
  color: #e2e8f0;
  border: 1px solid #26344d;
  border-radius: 7px;
  padding: 5px 10px;
  box-shadow: none;
}

button:hover {
  background-color: #1e2a40;
  border-color: #364b6e;
  color: #f8fafc;
}

button:disabled {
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

.rail-btn {
  background-color: #070a10;
  border: 1px solid #070a10;
  border-left: 3px solid #070a10;
  border-radius: 7px;
  color: #5b6d88;
  padding: 8px;
  min-width: 34px;
  min-height: 34px;
}

.rail-btn:hover {
  background-color: #111927;
  color: #e2e8f0;
}

.rail-btn.active-rail {
  background-image: linear-gradient(to right, #102a3b, #0e1726);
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

.mini-btn {
  background-color: transparent;
  border: 1px solid transparent;
  color: #70829e;
  padding: 4px;
  border-radius: 6px;
  min-width: 24px;
  min-height: 24px;
}

.mini-btn:hover {
  background-color: #1c283e;
  border-color: #2b3c58;
  color: #f8fafc;
}

.mini-btn.active-mini {
  background-color: #0f2b3a;
  border-color: #1c5f7a;
  color: #22d3ee;
}

entry {
  background-color: #070a10;
  color: #e2e8f0;
  border: 1px solid #212e45;
  border-radius: 8px;
  padding: 5px 9px;
  font-size: 11px;
  caret-color: #22d3ee;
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

.tab-btn {
  background-color: transparent;
  border: none;
  color: #7c8da6;
  font-size: 11px;
  font-weight: 600;
  padding: 6px 6px 7px 9px;
  border-radius: 0;
  box-shadow: none;
}

.tab-btn:hover { background-color: transparent; color: #e2e8f0; }
.active-tab .tab-btn { color: #f8fafc; font-weight: 700; }
.tab-icon { color: #526480; }
.active-tab .tab-icon { color: #22d3ee; }
.dirty-dot { color: #fbbf24; font-size: 9px; }

.tab-close {
  background-color: transparent;
  border: none;
  color: #526480;
  padding: 3px;
  border-radius: 5px;
  min-width: 19px;
  min-height: 19px;
  box-shadow: none;
}

.tab-close:hover {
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

.crumb-chip {
  background-color: #131b2a;
  border: 1px solid #223047;
  border-radius: 5px;
  color: #8295b2;
  font-size: 9px;
  font-weight: 800;
  padding: 2px 7px;
  min-height: 20px;
  box-shadow: none;
}

.crumb-chip:hover {
  background-color: #1c283e;
  border-color: #364b6e;
  color: #f8fafc;
}

.crumb-chip.active-crumb {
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
  font-family: "JetBrains Mono", "Fira Code", "Cascadia Code", monospace;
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
  font-family: "JetBrains Mono", "Fira Code", monospace;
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

.snippet-btn {
  background-color: #182235;
  border: 1px solid #26354f;
  color: #e2e8f0;
  font-size: 11px;
  font-weight: 600;
  padding: 7px 12px;
  border-radius: 7px;
}

.snippet-btn:hover {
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

static void activate(GtkApplication* app, gpointer data) {
  IdeState* state = static_cast<IdeState*>(data);
  GtkWidget* window = gtk_application_window_new(app);
  state->window = window;
  gtk_window_set_title(GTK_WINDOW(window), "Olitin Studio");
  gtk_window_set_default_size(GTK_WINDOW(window), 1240, 760);

  GtkCssProvider* css = gtk_css_provider_new();
  load_css(css, kStudioCss);
  gtk_style_context_add_provider_for_display(
      gdk_display_get_default(), GTK_STYLE_PROVIDER(css),
      GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
  g_object_unref(css);

  state->font_css = gtk_css_provider_new();
  gtk_style_context_add_provider_for_display(
      gdk_display_get_default(), GTK_STYLE_PROVIDER(state->font_css),
      GTK_STYLE_PROVIDER_PRIORITY_APPLICATION + 1);

  // HeaderBar
  GtkWidget* header = gtk_header_bar_new();
  gtk_header_bar_set_show_title_buttons(GTK_HEADER_BAR(header), TRUE);
  gtk_window_set_titlebar(GTK_WINDOW(window), header);

  // Sol: Logo (olitin_logo.png otomatik algılanır) + Marka
  GtkWidget* brand = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  GtkWidget* logo_frame = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_add_css_class(logo_frame, "logo-frame");
  gtk_widget_set_halign(logo_frame, GTK_ALIGN_CENTER);
  gtk_widget_set_valign(logo_frame, GTK_ALIGN_CENTER);

  std::string logo_path = find_logo_path();
  if (!logo_path.empty()) {
    GtkWidget* logo_img = gtk_image_new_from_file(logo_path.c_str());
    gtk_image_set_pixel_size(GTK_IMAGE(logo_img), 22);
    gtk_box_append(GTK_BOX(logo_frame), logo_img);
  } else {
    GtkWidget* mark = gtk_label_new("<>");
    gtk_widget_add_css_class(mark, "brand-mark-text");
    gtk_widget_set_margin_start(mark, 3);
    gtk_widget_set_margin_end(mark, 3);
    gtk_box_append(GTK_BOX(logo_frame), mark);
  }

  GtkWidget* brand_olitin = gtk_label_new("OLITIN");
  gtk_widget_add_css_class(brand_olitin, "brand-olitin");
  GtkWidget* brand_studio = gtk_label_new("STUDIO");
  gtk_widget_add_css_class(brand_studio, "brand-studio");
  GtkWidget* brand_ver = gtk_label_new("v3");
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
      make_action_btn("document-new-symbolic", "Yeni", "Yeni sekme (Ctrl+N)", "seg-btn");
  GtkWidget* open_btn =
      make_action_btn("document-open-symbolic", "Aç", "Dosya aç (Ctrl+O)", "seg-btn");
  GtkWidget* save_btn =
      make_action_btn("document-save-symbolic", "Kaydet", "Kaydet (Ctrl+S)", "seg-btn");
  GtkWidget* folder_btn =
      make_action_btn("folder-open-symbolic", "Proje", "Proje klasörü aç", "seg-btn");
  gtk_box_append(GTK_BOX(seg_group), new_btn);
  gtk_box_append(GTK_BOX(seg_group), make_seg_sep());
  gtk_box_append(GTK_BOX(seg_group), open_btn);
  gtk_box_append(GTK_BOX(seg_group), make_seg_sep());
  gtk_box_append(GTK_BOX(seg_group), save_btn);
  gtk_box_append(GTK_BOX(seg_group), make_seg_sep());
  gtk_box_append(GTK_BOX(seg_group), folder_btn);
  gtk_header_bar_pack_start(GTK_HEADER_BAR(header), seg_group);

  // Orta: Komuta Rozeti
  GtkWidget* cmd_pill = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 7);
  gtk_widget_add_css_class(cmd_pill, "command-pill");
  GtkWidget* cmd_icon = gtk_image_new_from_icon_name("text-x-script-symbolic");
  gtk_image_set_pixel_size(GTK_IMAGE(cmd_icon), 13);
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
      make_icon_button("utilities-terminal-symbolic", "Konsol (Ctrl+J)");

  // Şablonlar Popover
  GtkWidget* snippet_menu_btn = gtk_menu_button_new();
  gtk_menu_button_set_icon_name(GTK_MENU_BUTTON(snippet_menu_btn),
                                "insert-object-symbolic");
  gtk_widget_set_tooltip_text(snippet_menu_btn, "Olitin Kod Şablonları");
  gtk_widget_add_css_class(snippet_menu_btn, "rail-btn");
  GtkWidget* snippet_popover = gtk_popover_new();
  GtkWidget* snippet_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
  GtkWidget* snippet_title = gtk_label_new("HIZLI ŞABLONLAR");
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
      make_icon_button("view-grid-symbolic", "Minimap Aç/Kapa (Ctrl+M)");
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
  gtk_box_append(GTK_BOX(rail), state->rail_minimap_btn);
  gtk_box_append(GTK_BOX(rail), state->rail_wrap_btn);
  gtk_box_append(GTK_BOX(rail), state->rail_zen_btn);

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
  gtk_menu_button_set_icon_name(GTK_MENU_BUTTON(add_file_menu),
                                "document-new-symbolic");
  gtk_widget_set_tooltip_text(add_file_menu, "Yeni Dosya Oluştur");
  gtk_widget_add_css_class(add_file_menu, "mini-btn");
  state->new_file_popover = gtk_popover_new();
  GtkWidget* nf_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 7);
  GtkWidget* nf_title = gtk_label_new("YENİ DOSYA");
  gtk_widget_add_css_class(nf_title, "sidebar-title");
  gtk_widget_set_halign(nf_title, GTK_ALIGN_START);
  state->new_file_entry = gtk_entry_new();
  gtk_entry_set_placeholder_text(GTK_ENTRY(state->new_file_entry), "ornek.oli");
  GtkWidget* nf_ok = gtk_button_new_with_label("Oluştur");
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
  GtkWidget* pa_spacer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_hexpand(pa_spacer, TRUE);
  GtkWidget* open_folder_mini =
      make_icon_button("folder-open-symbolic", "Klasör seç", "mini-btn");
  g_signal_connect(state->show_all_button, "clicked",
                   G_CALLBACK(show_all_toggled), state);
  g_signal_connect(refresh_btn, "clicked", G_CALLBACK(refresh_clicked), state);
  g_signal_connect(open_folder_mini, "clicked", G_CALLBACK(folder_clicked),
                   state);

  gtk_box_append(GTK_BOX(proj_actions), add_file_menu);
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

  // Satır İçi Arama
  state->find_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
  gtk_widget_add_css_class(state->find_bar, "find-bar");
  gtk_widget_set_visible(state->find_bar, FALSE);
  state->find_entry = gtk_search_entry_new();
  gtk_search_entry_set_placeholder_text(GTK_SEARCH_ENTRY(state->find_entry),
                                        "Kod içinde ara...");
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
  gtk_box_append(GTK_BOX(state->find_bar), state->find_entry);
  gtk_box_append(GTK_BOX(state->find_bar), state->find_count_label);
  gtk_box_append(GTK_BOX(state->find_bar), find_prev_btn);
  gtk_box_append(GTK_BOX(state->find_bar), find_next_btn);
  gtk_box_append(GTK_BOX(state->find_bar), find_close_btn);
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

  GtkWidget* editor_scroll = gtk_scrolled_window_new();
  gtk_widget_set_hexpand(editor_scroll, TRUE);
  gtk_widget_set_vexpand(editor_scroll, TRUE);
  gtk_scrolled_window_set_min_content_height(
      GTK_SCROLLED_WINDOW(editor_scroll), 210);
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

  GtkWidget* console_header = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
  gtk_widget_add_css_class(console_header, "console-header");
  state->console_dot = gtk_label_new("●");
  gtk_widget_add_css_class(state->console_dot, "dot-idle");
  GtkWidget* console_title = gtk_label_new("TERMİNAL & ÇIKTI");
  gtk_widget_add_css_class(console_title, "console-title");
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
  g_signal_connect(copy_btn, "clicked", G_CALLBACK(copy_output_clicked), state);
  g_signal_connect(clear_btn, "clicked", G_CALLBACK(clear_output_clicked),
                   state);
  g_signal_connect(hide_console_btn, "clicked",
                   G_CALLBACK(toggle_console_clicked), state);

  gtk_box_append(GTK_BOX(console_header), state->console_dot);
  gtk_box_append(GTK_BOX(console_header), console_title);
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
  gtk_box_append(GTK_BOX(state->console_panel), console_header);
  gtk_box_append(GTK_BOX(state->console_panel), output_scroll);

  // Paneller
  state->center_paned = gtk_paned_new(GTK_ORIENTATION_VERTICAL);
  gtk_paned_set_position(GTK_PANED(state->center_paned), 490);
  gtk_paned_set_wide_handle(GTK_PANED(state->center_paned), FALSE);
  gtk_paned_set_start_child(GTK_PANED(state->center_paned), editor_column);
  gtk_paned_set_end_child(GTK_PANED(state->center_paned), state->console_panel);
  gtk_paned_set_shrink_start_child(GTK_PANED(state->center_paned), FALSE);
  gtk_paned_set_shrink_end_child(GTK_PANED(state->center_paned), FALSE);

  state->main_paned = gtk_paned_new(GTK_ORIENTATION_HORIZONTAL);
  gtk_paned_set_position(GTK_PANED(state->main_paned), 245);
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
  GtkWidget* indent_badge = gtk_label_new("4 Boşluk");
  gtk_widget_add_css_class(indent_badge, "status-pill");
  GtkWidget* encoding_badge = gtk_label_new("UTF-8");
  gtk_widget_add_css_class(encoding_badge, "status-pill");
  GtkWidget* runtime_badge = gtk_label_new("OLITIN");
  gtk_widget_add_css_class(runtime_badge, "status-runtime");

  gtk_box_append(GTK_BOX(status_bar), state->status_dot);
  gtk_box_append(GTK_BOX(status_bar), state->status_label);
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

  update_font_css(state);
  apply_panel_states(state);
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
  set_output(state,
             "❯ Olitin Studio v3.0 hazır.\nÇalıştırmak için F5 tuşuna bas.\n",
             "meta");

  gtk_window_present(GTK_WINDOW(window));
}

int main(int argc, char** argv) {
  IdeState state;
  GtkApplication* app =
      gtk_application_new("com.olitin.Studio", G_APPLICATION_DEFAULT_FLAGS);
  g_signal_connect(app, "activate", G_CALLBACK(activate), &state);
  int status = g_application_run(G_APPLICATION(app), argc, argv);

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
  g_object_unref(app);
  return status;
}