// Product Gtk shell. Blits the kernel frame from /tmp/cad_app and writes cmd.txt.
// The kernel hardcodes that directory. Icons ship in CAD/host/icons.
//
//   make -C CAD/host gtk
//   ./CAD/scripts/run_cad_app.sh
//
// The teal chip and the teal bar on a tree row are the playhead: the model
// is built through that step. A click boxes that row. Click empty view, or
// Escape, and the box goes. The playhead stays. A failure stays on the red
// card. A success is green and leaves on its own.
// Tree boxes come from tree.txt. A viewport corner box waits on the renderer.
//
// Copyright (c) 2025-2026 Sean Collins, 2 Paws Machine and Engineering.
// Licensed under the Sean Collins Software License (SCSL v1.0).

#include <gtk/gtk.h>
#include <cairo/cairo.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdint.h>
#include <errno.h>
#include <math.h>
#include <sys/stat.h>
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

enum { FEAT_N = 6 };

enum {
    ID_LINE = 1,
    ID_FILLET2,
    ID_FILLET3
};

struct Feat {
    const char *icon;
    const char *name;
    const char *tip;
    int depth;
    int minus;
};

static const Feat g_feat[FEAT_N] = {
    {"sketch", "Sketch 1", "Sketch on the XY plane", 1, 0},
    {"rectangle", "Rect  40×24", "Rectangle on Sketch 1", 2, 0},
    {"extrude", "Extrude  H=20", "Body 1, height 20", 1, 0},
    {"sketch_on_face", "Sketch 2", "Sketch on the top face", 1, 0},
    {"extrude", "Cut  H=8", "Extrude cut. Ahead of the playhead.", 1, 1},
    {"sweep", "Sweep", "Sweep. Ahead of the playhead.", 1, 0},
};

struct Hit {
    double x, y, w, h;
    int feat;
};

struct Act {
    int light;
    int card; /* 2 = fillet 2D sentence, 3 = fillet 3D sentence */
    const char *cmd; /* live kernel command. NULL in the fake demo. */
};

struct Lit {
    GtkWidget *w;
    int id;
};

static char g_icon_dir[512];
static int g_cursor = 3;
static int g_sel = -1;
static int g_hover = -1;
static int g_card = 0;
static int g_rebuild = 0;
static char g_err[240];

static GtkWidget *g_da;
static GtkWidget *g_rows[FEAT_N];
static GtkWidget *g_chips;
static GtkWidget *g_readout;
static GtkWidget *g_status;
static GtkWidget *g_card_box;
static GtkWidget *g_card_lab;
static GtkWidget *g_card_ico;
static int g_card_ok = 0;
static guint g_ok_timer = 0;
static GtkWidget *g_mode;
static Lit g_lit[80];
static int g_nlit = 0;
static Act g_act[160];
static int g_nact = 0;
static Hit g_hit[8];
static int g_nhit = 0;

struct Ico {
    char key[72];
    GdkPixbuf *pb;
};
static Ico g_ico[128];
static int g_nico = 0;

static int g_live = 0;
static char g_state[512];
static GtkWidget *g_win;
static GtkWidget *g_tree;
static GtkWidget *g_hud_bar;
static char path_meta[600], path_frame[600], path_gen[600], path_cmd[600];
static char path_status[600], path_tool[600], path_hud[600];
static char path_hist[600], path_tree[600], path_dimhud[600], path_notice[600];
static char path_path[600], path_cmds[600], path_parts[600];

static cairo_surface_t *g_frame = NULL;
static int g_fw = 0, g_fh = 0, g_ox = 0, g_oy = 0, g_last_gen = -1;

static int g_dragging = 0, g_moved = 0, g_mmb = 0;
static int g_down_fx = 0, g_down_fy = 0, g_last_fx = 0, g_last_fy = 0;
static int g_have_anchor = 0;
static int g_click_sh = 0;
static int g_pend_hover = 0, g_hover_fx = 0, g_hover_fy = 0;
static int g_last_hx = -999, g_last_hy = -999;

static char g_notice[512];
static char g_status_txt[512];
static char g_hud_line[512];
static time_t g_notice_mt = 0;

static char g_dimhud[256];
static char g_dimbuf[40];
static int g_dimn = 0, g_dim_sel = 0, g_dim_kind = 0;
static int g_ang_axis = 0, g_ang_field = 1;
static int g_ang_src = 0, g_ang_hold = 0, g_ang_hold_gen = 0;
static int g_hud_blink = 0, g_hud_idle = 0;
static int g_hud_x = 0, g_hud_y = 0, g_hud_w = 0, g_hud_h = 0;
static int g_hud_rows = 0, g_hud_row0 = 0, g_hud_rowh = 30;
static int g_pie_on = 0, g_pie_n = 0, g_pie_hit = -1, g_pie_cx = 0, g_pie_cy = 0;
static char g_pie_cmd[12][40], g_pie_lab[12][40];
static int g_pie_sub = -1, g_pie_vn = 0, g_pie_vhit = -1;
static char g_pie_vcmd[8][40], g_pie_vlab[8][24];
static char g_doc_name[64];
static int g_dirty = 0;
static GtkWidget *g_fold_btn = NULL;
static int g_tree_open_all = 1;

struct HistStep {
    char label[80];
};
static HistStep g_hstep[64];
static int g_hn = 0, g_hc = 0;
static char g_hist_cache[8192];

struct TRow {
    int depth;
    char kind;
    int id;
    char mark;
    char label[80];
    int future;
    int hidden;
    int parent;
    int has_child;
};
static TRow g_trow[160];
static int g_tn = 0;
static char g_tree_cache[16384];
static char g_fold_key[96][12];
static int g_nfold = 0;
static char g_menu_kind = 0;
static int g_menu_id = 0;

static void write_cmd(const char *s);
static void draw_live(cairo_t *cr, int W, int H);
static gboolean live_button(GdkEventButton *ev);
static gboolean live_motion(GdkEventMotion *ev);
static gboolean live_key(GdkEventKey *ev);
static void live_command(Act *a);
static void rebuild_live_chips(void);
static void on_save(GtkWidget *, gpointer);
static void on_help(GtkButton *, gpointer);
static int confirm_leave(const char *then_cmd);
static void sanitize_doc_name(char *d, size_t dn, const char *s);

static Act *act_new(int light, int card, const char *cmd = NULL) {
    if (g_nact >= 160) g_nact = 159;
    g_act[g_nact].light = light;
    g_act[g_nact].card = card;
    g_act[g_nact].cmd = cmd;
    return &g_act[g_nact++];
}

static void remember(GtkWidget *b, int id) {
    if (g_nlit >= 80) return;
    g_lit[g_nlit].w = b;
    g_lit[g_nlit].id = id;
    g_nlit++;
}

static GdkPixbuf *add_minus(GdkPixbuf *src) {
    int w = gdk_pixbuf_get_width(src);
    int h = gdk_pixbuf_get_height(src);
    cairo_surface_t *sf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, w, h);
    cairo_t *cr = cairo_create(sf);
    gdk_cairo_set_source_pixbuf(cr, src, 0, 0);
    cairo_paint(cr);
    double r = w * 0.22;
    if (r < 4) r = 4;
    double cx = w - r - 0.4;
    double cy = h - r - 0.4;
    cairo_set_source_rgb(cr, 0.91, 0.34, 0.29);
    cairo_arc(cr, cx, cy, r, 0, 6.283185);
    cairo_fill(cr);
    cairo_set_source_rgb(cr, 1, 1, 1);
    cairo_set_line_width(cr, r * 0.38);
    cairo_move_to(cr, cx - r * 0.5, cy);
    cairo_line_to(cr, cx + r * 0.5, cy);
    cairo_stroke(cr);
    GdkPixbuf *out = gdk_pixbuf_get_from_surface(sf, 0, 0, w, h);
    cairo_destroy(cr);
    cairo_surface_destroy(sf);
    return out;
}

static GdkPixbuf *load_icon(const char *base, int px, int minus) {
    char key[72];
    snprintf(key, sizeof key, "%s@%d%s", base, px, minus ? "-" : "");
    for (int i = 0; i < g_nico; i++) {
        if (strcmp(g_ico[i].key, key) == 0) return g_ico[i].pb;
    }
    char path[700];
    snprintf(path, sizeof path, "%s/%s.svg", g_icon_dir, base);
    GError *err = NULL;
    GdkPixbuf *pb = gdk_pixbuf_new_from_file_at_scale(path, px, px, TRUE, &err);
    if (!pb) {
        if (err) g_error_free(err);
        return NULL;
    }
    if (minus) {
        GdkPixbuf *marked = add_minus(pb);
        g_object_unref(pb);
        pb = marked;
    }
    if (pb && g_nico < 128) {
        snprintf(g_ico[g_nico].key, sizeof g_ico[g_nico].key, "%s", key);
        g_ico[g_nico].pb = pb;
        g_nico++;
    }
    return pb;
}

static GtkWidget *img_of(const char *base, int px, int minus) {
    GdkPixbuf *pb = load_icon(base, px, minus);
    if (!pb) return NULL;
    return gtk_image_new_from_pixbuf(pb);
}

static int find_icons(const char *arg) {
    const char *env = getenv("CAD_ICON_DIR");
    char exe_icons[512];
    exe_icons[0] = 0;
    char exe[400];
    ssize_t nr = readlink("/proc/self/exe", exe, sizeof exe - 1);
    if (nr > 0) {
        exe[nr] = 0;
        char *slash = strrchr(exe, '/');
        if (slash) {
            *slash = 0;
            snprintf(exe_icons, sizeof exe_icons, "%s/icons", exe);
        }
    }
    const char *cands[8];
    int n = 0;
    if (arg && arg[0]) cands[n++] = arg;
    if (env && env[0]) cands[n++] = env;
    if (exe_icons[0]) cands[n++] = exe_icons;
    cands[n++] = "CAD/host/icons";
    cands[n++] = "/tmp/cad_icons/cad_timeline_icons";
    cands[n++] = "/home/bob/Downloads/cad_timeline_icons";
    for (int i = 0; i < n; i++) {
        char p[700];
        snprintf(p, sizeof p, "%s/sketch.svg", cands[i]);
        if (access(p, R_OK) == 0) {
            snprintf(g_icon_dir, sizeof g_icon_dir, "%s", cands[i]);
            return 1;
        }
    }
    g_icon_dir[0] = 0;
    return 0;
}

static void layout_hits(int W, int H) {
    g_nhit = 0;
    double cx = W * 0.56;
    double cy = H * 0.48;
    auto add = [&](int feat, double x, double y, double w, double h) {
        if (feat > g_cursor || g_nhit >= 8) return;
        g_hit[g_nhit].x = x;
        g_hit[g_nhit].y = y;
        g_hit[g_nhit].w = w;
        g_hit[g_nhit].h = h;
        g_hit[g_nhit].feat = feat;
        g_nhit++;
    };
    add(0, cx - 230, cy + 8, 108, 70);
    add(2, cx - 90, cy - 36, 200, 150);
    add(3, cx - 36, cy - 92, 96, 48);
    add(4, cx + 18, cy + 8, 52, 40);
    add(5, cx + 140, cy - 8, 86, 86);
}

static const Hit *hit_of(int feat) {
    int want = (feat == 1) ? 0 : feat;
    for (int i = 0; i < g_nhit; i++) {
        if (g_hit[i].feat == want) return &g_hit[i];
    }
    return NULL;
}

static int hit_at(double x, double y) {
    for (int i = g_nhit - 1; i >= 0; i--) {
        Hit *h = &g_hit[i];
        if (x >= h->x && y >= h->y && x <= h->x + h->w && y <= h->y + h->h)
            return h->feat;
    }
    return -1;
}

static void draw_corners(cairo_t *cr, double x, double y, double w, double h) {
    double t = 12;
    cairo_set_line_width(cr, 1.6);
    cairo_move_to(cr, x, y + t);
    cairo_line_to(cr, x, y);
    cairo_line_to(cr, x + t, y);
    cairo_move_to(cr, x + w - t, y);
    cairo_line_to(cr, x + w, y);
    cairo_line_to(cr, x + w, y + t);
    cairo_move_to(cr, x, y + h - t);
    cairo_line_to(cr, x, y + h);
    cairo_line_to(cr, x + t, y + h);
    cairo_move_to(cr, x + w - t, y + h);
    cairo_line_to(cr, x + w, y + h);
    cairo_line_to(cr, x + w, y + h - t);
    cairo_stroke(cr);
}

static void paint_shape(cairo_t *cr, const Hit *h) {
    double x = h->x, y = h->y, w = h->w, hh = h->h;
    if (h->feat == 0) {
        cairo_set_source_rgba(cr, 0.10, 0.16, 0.20, 0.9);
        cairo_rectangle(cr, x, y, w, hh);
        cairo_fill(cr);
        cairo_set_source_rgb(cr, 0.56, 0.87, 0.88);
        cairo_set_line_width(cr, 1.4);
        cairo_rectangle(cr, x + 8, y + 10, w - 22, hh - 22);
        cairo_stroke(cr);
    } else if (h->feat == 2) {
        double d = 26;
        cairo_set_source_rgb(cr, 0.14, 0.19, 0.26);
        cairo_rectangle(cr, x, y + d, w - d, hh - d);
        cairo_fill(cr);
        cairo_move_to(cr, x, y + d);
        cairo_line_to(cr, x + d, y);
        cairo_line_to(cr, x + w, y);
        cairo_line_to(cr, x + w - d, y + d);
        cairo_close_path(cr);
        cairo_set_source_rgb(cr, 0.20, 0.28, 0.38);
        cairo_fill_preserve(cr);
        cairo_set_source_rgb(cr, 0.42, 0.58, 0.72);
        cairo_set_line_width(cr, 1.1);
        cairo_stroke(cr);
        cairo_move_to(cr, x + w - d, y + d);
        cairo_line_to(cr, x + w, y);
        cairo_line_to(cr, x + w, y + hh - d);
        cairo_line_to(cr, x + w - d, y + hh);
        cairo_close_path(cr);
        cairo_set_source_rgb(cr, 0.16, 0.22, 0.30);
        cairo_fill_preserve(cr);
        cairo_set_source_rgb(cr, 0.42, 0.58, 0.72);
        cairo_stroke(cr);
        cairo_rectangle(cr, x, y + d, w - d, hh - d);
        cairo_stroke(cr);
    } else if (h->feat == 3) {
        cairo_set_source_rgba(cr, 0.95, 0.61, 0.22, 0.18);
        cairo_rectangle(cr, x, y, w, hh);
        cairo_fill(cr);
        cairo_set_source_rgb(cr, 0.95, 0.61, 0.22);
        cairo_set_line_width(cr, 1.5);
        cairo_rectangle(cr, x, y, w, hh);
        cairo_stroke(cr);
    } else if (h->feat == 4) {
        cairo_set_source_rgba(cr, 0.91, 0.34, 0.29, 0.25);
        cairo_rectangle(cr, x, y, w, hh);
        cairo_fill(cr);
        cairo_set_source_rgb(cr, 0.91, 0.34, 0.29);
        cairo_set_line_width(cr, 1.4);
        cairo_rectangle(cr, x, y, w, hh);
        cairo_stroke(cr);
    } else if (h->feat == 5) {
        cairo_set_source_rgb(cr, 0.24, 0.48, 0.62);
        cairo_set_line_width(cr, 10);
        cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
        cairo_move_to(cr, x + 8, y + hh - 10);
        cairo_curve_to(cr, x + 8, y + 16, x + w - 12, y + 10, x + w - 8, y + hh * 0.45);
        cairo_stroke(cr);
    }
}

static gboolean on_draw(GtkWidget *w, cairo_t *cr, gpointer) {
    GtkAllocation a;
    gtk_widget_get_allocation(w, &a);
    if (g_live) {
        draw_live(cr, a.width, a.height);
        return FALSE;
    }
    layout_hits(a.width, a.height);
    cairo_set_source_rgb(cr, 0.07, 0.09, 0.12);
    cairo_paint(cr);
    cairo_set_source_rgb(cr, 0.10, 0.13, 0.18);
    cairo_set_line_width(cr, 1);
    for (int x = 0; x < a.width; x += 28) {
        cairo_move_to(cr, x + 0.5, 0);
        cairo_line_to(cr, x + 0.5, a.height);
    }
    for (int y = 0; y < a.height; y += 28) {
        cairo_move_to(cr, 0, y + 0.5);
        cairo_line_to(cr, a.width, y + 0.5);
    }
    cairo_stroke(cr);
    for (int i = 0; i < g_nhit; i++) paint_shape(cr, &g_hit[i]);
    if (g_hover >= 0 && g_hover != g_sel) {
        const Hit *h = hit_of(g_hover);
        if (h) {
            cairo_set_source_rgb(cr, 0.35, 0.42, 0.55);
            draw_corners(cr, h->x - 6, h->y - 6, h->w + 12, h->h + 12);
        }
    }
    if (g_sel >= 0) {
        const Hit *h = hit_of(g_sel);
        if (h) {
            double x = h->x - 7, y = h->y - 7, w = h->w + 14, hh = h->h + 14;
            cairo_set_source_rgba(cr, 0.0, 0.77, 0.78, 0.12);
            cairo_rectangle(cr, x, y, w, hh);
            cairo_fill(cr);
            cairo_set_source_rgb(cr, 0.0, 0.77, 0.78);
            draw_corners(cr, x, y, w, hh);
        }
    }
    return FALSE;
}

static void refresh_status(void) {
    char buf[280];
    if (g_live) {
        const char *s = g_notice[0] ? g_notice : (g_status_txt[0] ? g_status_txt : "waiting for the model");
        if (g_status) gtk_label_set_text(GTK_LABEL(g_status), s);
        return;
    }
    if (g_card) {
        snprintf(buf, sizeof buf, "%s", g_err);
    } else if (g_sel < 0) {
        snprintf(buf, sizeof buf, "Playhead %d / %d   %s. Nothing clicked.",
                 g_cursor + 1, FEAT_N, g_feat[g_cursor].name);
    } else {
        snprintf(buf, sizeof buf, "Clicked: %s.", g_feat[g_sel].name);
    }
    if (g_status) gtk_label_set_text(GTK_LABEL(g_status), buf);
    if (g_readout) {
        char rd[96];
        snprintf(rd, sizeof rd, "%d / %d    %s", g_cursor + 1, FEAT_N, g_feat[g_cursor].name);
        gtk_label_set_text(GTK_LABEL(g_readout), rd);
    }
}

static void style_rows(void) {
    for (int i = 0; i < FEAT_N; i++) {
        if (!g_rows[i]) continue;
        GtkStyleContext *c = gtk_widget_get_style_context(g_rows[i]);
        gtk_style_context_remove_class(c, "sel");
        gtk_style_context_remove_class(c, "here");
        if (i == g_sel) gtk_style_context_add_class(c, "sel");
        else if (i == g_cursor) gtk_style_context_add_class(c, "here");
        gtk_widget_set_opacity(g_rows[i], i > g_cursor ? 0.40 : 1.0);
    }
}

static void rebuild_chips(void);

static gboolean rebuild_idle(gpointer) {
    g_rebuild = 0;
    rebuild_chips();
    return G_SOURCE_REMOVE;
}

static void queue_chips(void) {
    if (g_rebuild) return;
    g_rebuild = 1;
    g_idle_add(rebuild_idle, NULL);
}

static void apply_sel(int feat, int move_cursor) {
    if (move_cursor && feat >= 0 && feat < FEAT_N) g_cursor = feat;
    g_sel = feat;
    if (g_hover == g_sel) g_hover = -1;
    style_rows();
    queue_chips();
    if (g_da) gtk_widget_queue_draw(g_da);
    refresh_status();
}

static void on_feat(GtkButton *, gpointer data) {
    apply_sel(GPOINTER_TO_INT(data), 1);
}

static gboolean on_view_btn(GtkWidget *, GdkEventButton *ev, gpointer) {
    if (g_live) return live_button(ev);
    if (ev->type != GDK_BUTTON_PRESS || ev->button != 1) return FALSE;
    int f = hit_at(ev->x, ev->y);
    if (f < 0) apply_sel(-1, 0);
    else apply_sel(f, 1);
    return TRUE;
}

static gboolean on_view_motion(GtkWidget *, GdkEventMotion *ev, gpointer) {
    if (g_live) return live_motion(ev);
    int f = hit_at(ev->x, ev->y);
    if (f == g_sel) f = -1;
    if (f != g_hover) {
        g_hover = f;
        if (g_da) gtk_widget_queue_draw(g_da);
    }
    return FALSE;
}

static gboolean on_view_leave(GtkWidget *, GdkEventCrossing *, gpointer) {
    if (g_live) return FALSE;
    if (g_hover != -1) {
        g_hover = -1;
        if (g_da) gtk_widget_queue_draw(g_da);
    }
    return FALSE;
}

static void hide_card(void) {
    if (g_ok_timer) {
        g_source_remove(g_ok_timer);
        g_ok_timer = 0;
    }
    g_card = 0;
    g_card_ok = 0;
    if (g_card_box) {
        gtk_style_context_remove_class(gtk_widget_get_style_context(g_card_box), "ok");
        gtk_widget_hide(g_card_box);
    }
    if (g_card_ico) gtk_widget_show(g_card_ico);
    refresh_status();
}

static gboolean ok_timeout(gpointer) {
    g_ok_timer = 0;
    if (g_card_ok) hide_card();
    return G_SOURCE_REMOVE;
}

/* 1 = failure (stays), 2 = success (green, leaves), 0 = a prompt. */
static int notice_kind(const char *s) {
    char buf[512];
    size_t n = 0;
    if (!s) return 0;
    for (; s[n] && n + 1 < sizeof buf; n++) {
        char c = s[n];
        if (c >= 'A' && c <= 'Z') c = (char)(c - 'A' + 'a');
        buf[n] = c;
    }
    buf[n] = 0;
    while (n && (buf[n - 1] == ' ' || buf[n - 1] == '\t')) buf[--n] = 0;
    if (strstr(buf, "fail") || strstr(buf, "refus") || strstr(buf, "error") ||
        strstr(buf, "fillet:") || strstr(buf, "cannot"))
        return 1;
    if (n >= 2 && buf[n - 2] == 'o' && buf[n - 1] == 'k' && (n == 2 || buf[n - 3] == ' '))
        return 2;
    return 0;
}

static gboolean pulse_off(gpointer) {
    if (g_card_box)
        gtk_style_context_remove_class(gtk_widget_get_style_context(g_card_box), "pulse");
    return G_SOURCE_REMOVE;
}

static void show_card(const char *markup, const char *plain) {
    int same = g_card && strcmp(g_err, plain) == 0;
    snprintf(g_err, sizeof g_err, "%s", plain);
    gtk_label_set_markup(GTK_LABEL(g_card_lab), markup);
    if (g_card_box)
        gtk_style_context_remove_class(gtk_widget_get_style_context(g_card_box), "ok");
    if (g_card_ico) gtk_widget_show(g_card_ico);
    g_card_ok = 0;
    gtk_widget_show(g_card_box);
    g_card = 1;
    if (same) {
        gtk_style_context_add_class(gtk_widget_get_style_context(g_card_box), "pulse");
        g_timeout_add(480, pulse_off, NULL);
    }
    refresh_status();
}

static void on_card_x(GtkButton *, gpointer) { hide_card(); }

static void light_tool(int id) {
    for (int i = 0; i < g_nlit; i++) {
        GtkStyleContext *c = gtk_widget_get_style_context(g_lit[i].w);
        if (g_lit[i].id == id) gtk_style_context_add_class(c, "on");
        else gtk_style_context_remove_class(c, "on");
    }
}

static void on_act(GtkWidget *, gpointer data) {
    Act *a = (Act *)data;
    light_tool(a->light);
    if (g_live) {
        live_command(a);
        return;
    }
    if (a->card == 2) {
        show_card("<b>Fillet.</b> Radius is larger than this corner. The sketch was not changed.",
                  "fillet: radius is larger than this corner");
    } else if (a->card == 3) {
        show_card("<b>Fillet.</b> Canal traces miss at the vertex. Constant R cannot join them.",
                  "fillet: canal traces miss at the vertex — constant R cannot join them");
    }
}

static gboolean on_key(GtkWidget *, GdkEventKey *ev, gpointer) {
    if (g_live) return live_key(ev);
    if (ev->keyval != GDK_KEY_Escape) return FALSE;
    if (g_card) hide_card();
    else apply_sel(-1, 0);
    return TRUE;
}

static void on_page(GtkNotebook *, GtkWidget *, guint page, gpointer) {
    if (g_live) {
        if (page == 1) write_cmd("solid");
        return;
    }
    const char *t = "  SKETCH MODE  ";
    if (page == 1) t = "  3D MODEL MODE  ";
    else if (page == 2) t = "  CONSTRUCT  ";
    else if (page >= 3) t = "  VIEW  ";
    if (g_mode) gtk_label_set_text(GTK_LABEL(g_mode), t);
}

static void rebuild_chips(void) {
    if (g_live) {
        rebuild_live_chips();
        return;
    }
    if (!g_chips) return;
    GList *kids = gtk_container_get_children(GTK_CONTAINER(g_chips));
    for (GList *l = kids; l; l = l->next) gtk_widget_destroy(GTK_WIDGET(l->data));
    g_list_free(kids);
    for (int i = 0; i < FEAT_N; i++) {
        if (i == g_cursor + 1) {
            GtkWidget *mk = img_of("rollback_marker", 30, 0);
            if (mk) gtk_box_pack_start(GTK_BOX(g_chips), mk, FALSE, FALSE, 1);
        }
        GtkWidget *b = gtk_button_new();
        gtk_widget_set_name(b, i == g_cursor ? "tlnow" : "tlchip");
        GtkWidget *box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 2);
        char num[8];
        snprintf(num, sizeof num, "%d", i + 1);
        gtk_box_pack_start(GTK_BOX(box), gtk_label_new(num), FALSE, FALSE, 0);
        GtkWidget *im = img_of(g_feat[i].icon, 24, g_feat[i].minus);
        if (im) gtk_box_pack_start(GTK_BOX(box), im, FALSE, FALSE, 0);
        gtk_container_add(GTK_CONTAINER(b), box);
        char tip[140];
        snprintf(tip, sizeof tip, "%d   %s\nClick to roll here.", i + 1, g_feat[i].name);
        gtk_widget_set_tooltip_text(b, tip);
        g_signal_connect(b, "clicked", G_CALLBACK(on_feat), GINT_TO_POINTER(i));
        if (i > g_cursor) gtk_widget_set_opacity(b, 0.40);
        gtk_box_pack_start(GTK_BOX(g_chips), b, FALSE, FALSE, 0);
    }
    gtk_widget_show_all(g_chips);
}

static GtkWidget *tool_btn(const char *icon, const char *tip, int id, int card, int words,
                           const char *cmd = NULL) {
    GtkWidget *b = gtk_button_new();
    gtk_widget_set_name(b, "tool-btn");
    if (words) {
        gtk_button_set_label(GTK_BUTTON(b), icon);
    } else {
        GtkWidget *im = img_of(icon, 26, 0);
        if (im) {
            gtk_button_set_image(GTK_BUTTON(b), im);
            gtk_button_set_always_show_image(GTK_BUTTON(b), TRUE);
        } else {
            gtk_button_set_label(GTK_BUTTON(b), tip);
        }
    }
    gtk_widget_set_tooltip_text(b, tip);
    remember(b, id);
    g_signal_connect(b, "clicked", G_CALLBACK(on_act), act_new(id, card, cmd));
    return b;
}

static GtkWidget *split_btn(const char *icon, const char *tip, int id, int words,
                            const char **items, const int *cards,
                            const char **cmds = NULL) {
    GtkWidget *b = gtk_menu_button_new();
    gtk_widget_set_name(b, "tool-btn");
    if (!words) {
        GtkWidget *im = img_of(icon, 26, 0);
        if (im) {
            gtk_button_set_image(GTK_BUTTON(b), im);
            gtk_button_set_always_show_image(GTK_BUTTON(b), TRUE);
        }
        gtk_button_set_label(GTK_BUTTON(b), "▾");
        gtk_button_set_image_position(GTK_BUTTON(b), GTK_POS_LEFT);
    } else {
        char lab[48];
        snprintf(lab, sizeof lab, "%s ▾", icon);
        gtk_button_set_label(GTK_BUTTON(b), lab);
    }
    gtk_widget_set_tooltip_text(b, tip);
    remember(b, id);
    GtkWidget *menu = gtk_menu_new();
    for (int i = 0; items[i]; i++) {
        if (strcmp(items[i], "-") == 0) {
            gtk_menu_shell_append(GTK_MENU_SHELL(menu), gtk_separator_menu_item_new());
            continue;
        }
        if (items[i][0] == '#') {
            GtkWidget *hd = gtk_menu_item_new_with_label(items[i] + 1);
            gtk_widget_set_sensitive(hd, FALSE);
            gtk_menu_shell_append(GTK_MENU_SHELL(menu), hd);
            continue;
        }
        GtkWidget *it = gtk_menu_item_new_with_label(items[i]);
        int card = cards ? cards[i] : 0;
        const char *cmd = (cmds && cmds[i]) ? cmds[i] : NULL;
        g_signal_connect(it, "activate", G_CALLBACK(on_act), act_new(id, card, cmd));
        gtk_menu_shell_append(GTK_MENU_SHELL(menu), it);
    }
    gtk_widget_show_all(menu);
    gtk_menu_button_set_popup(GTK_MENU_BUTTON(b), menu);
    return b;
}

static GtkWidget *tab_box(void) {
    GtkWidget *b = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    gtk_widget_set_margin_start(b, 10);
    gtk_widget_set_margin_end(b, 10);
    gtk_widget_set_margin_top(b, 8);
    gtk_widget_set_margin_bottom(b, 8);
    return b;
}

static void add_tab(GtkWidget *nb, const char *title, GtkWidget *body) {
    GtkWidget *scr = gtk_scrolled_window_new(NULL, NULL);
    gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(scr),
                                   GTK_POLICY_AUTOMATIC, GTK_POLICY_NEVER);
    gtk_scrolled_window_set_propagate_natural_height(GTK_SCROLLED_WINDOW(scr), TRUE);
    gtk_container_add(GTK_CONTAINER(scr), body);
    gtk_notebook_append_page(GTK_NOTEBOOK(nb), scr, gtk_label_new(title));
}

static GtkWidget *tree_row(int feat) {
    GtkWidget *b = gtk_button_new();
    gtk_style_context_add_class(gtk_widget_get_style_context(b), "trow");
    gtk_button_set_relief(GTK_BUTTON(b), GTK_RELIEF_NONE);
    gtk_widget_set_halign(b, GTK_ALIGN_FILL);
    gtk_widget_set_margin_start(b, 6 + g_feat[feat].depth * 14);
    GtkWidget *box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    gtk_container_add(GTK_CONTAINER(b), box);
    GtkWidget *im = img_of(g_feat[feat].icon, 16, g_feat[feat].minus);
    if (im) gtk_box_pack_start(GTK_BOX(box), im, FALSE, FALSE, 0);
    GtkWidget *lab = gtk_label_new(g_feat[feat].name);
    gtk_label_set_xalign(GTK_LABEL(lab), 0);
    gtk_box_pack_start(GTK_BOX(box), lab, FALSE, FALSE, 0);
    gtk_widget_set_tooltip_text(b, g_feat[feat].tip);
    g_signal_connect(b, "clicked", G_CALLBACK(on_feat), GINT_TO_POINTER(feat));
    g_rows[feat] = b;
    return b;
}

static GtkWidget *tree_head(const char *text, int depth) {
    GtkWidget *l = gtk_label_new(text);
    gtk_label_set_xalign(GTK_LABEL(l), 0);
    gtk_widget_set_margin_start(l, 8 + depth * 14);
    gtk_widget_set_name(l, "thead");
    return l;
}

static void write_cmd(const char *s) {
    if (!s || !g_live) return;
    int tries;
    for (tries = 0; tries < 60; tries++) {
        FILE *cf = fopen(path_cmd, "r");
        int busy = 0;
        if (cf) {
            int c = fgetc(cf);
            if (c != EOF && c != '\n' && c != '\r') busy = 1;
            fclose(cf);
        }
        if (!busy) break;
        usleep(2000);
    }
    FILE *f = fopen(path_cmd, "w");
    if (!f) return;
    fputs(s, f);
    fputc('\n', f);
    fclose(f);
}

static void paths_init(void) {
    const char *dir = g_state[0] ? g_state : "/tmp/cad_app";
    snprintf(path_meta, sizeof path_meta, "%s/meta.bin", dir);
    snprintf(path_frame, sizeof path_frame, "%s/frame.raw", dir);
    snprintf(path_gen, sizeof path_gen, "%s/gen.txt", dir);
    snprintf(path_cmd, sizeof path_cmd, "%s/cmd.txt", dir);
    snprintf(path_status, sizeof path_status, "%s/status.txt", dir);
    snprintf(path_notice, sizeof path_notice, "%s/notice.txt", dir);
    snprintf(path_tool, sizeof path_tool, "%s/tool.txt", dir);
    snprintf(path_hud, sizeof path_hud, "%s/hud.txt", dir);
    snprintf(path_hist, sizeof path_hist, "%s/hist.txt", dir);
    snprintf(path_tree, sizeof path_tree, "%s/tree.txt", dir);
    snprintf(path_dimhud, sizeof path_dimhud, "%s/dimhud.txt", dir);
    snprintf(path_path, sizeof path_path, "%s/path.txt", dir);
    snprintf(path_cmds, sizeof path_cmds, "%s/cmds.txt", dir);
    snprintf(path_parts, sizeof path_parts, "%s/parts.txt", dir);
}

static void read_line_file(const char *path, char *buf, size_t n) {
    buf[0] = 0;
    FILE *f = fopen(path, "r");
    if (!f) return;
    if (fgets(buf, (int)n, f)) {
        size_t L = strlen(buf);
        while (L && (buf[L - 1] == '\n' || buf[L - 1] == '\r')) buf[--L] = 0;
    }
    fclose(f);
}

static int read_gen(void) {
    FILE *f = fopen(path_gen, "r");
    if (!f) return -1;
    int g = -1;
    if (fscanf(f, "%d", &g) != 1) g = -1;
    fclose(f);
    return g;
}

static void read_tool_state(int *mode, int *tool, int *nclick) {
    *mode = 0;
    *tool = 0;
    *nclick = 0;
    FILE *f = fopen(path_tool, "r");
    if (!f) return;
    int dirty = 0;
    if (fscanf(f, "%d %d %d %d", mode, tool, nclick, &dirty) < 1) *mode = 0;
    fclose(f);
}

static int tool_is_select(int tool) {
    return tool == 4 || tool == 5 || tool == 7 || tool == 19;
}

static int click_multi_mask(guint state) {
    if (state & (GDK_SHIFT_MASK | GDK_CONTROL_MASK | GDK_MOD1_MASK)) return 1;
    return 0;
}

static int load_frame(void) {
    int fd = open(path_meta, O_RDONLY);
    if (fd < 0) return -1;
    int32_t hdr[3];
    if (read(fd, hdr, 12) != 12) {
        close(fd);
        return -1;
    }
    close(fd);
    int w = hdr[0], h = hdr[1], pitch = hdr[2];
    if (w < 16 || h < 16 || w > 4096 || h > 4096) return -1;
    if (pitch < w * 4 || pitch > w * 8) return -1;
    size_t sz = (size_t)pitch * (size_t)h;
    uint8_t *pix = (uint8_t *)malloc(sz);
    if (!pix) return -1;
    fd = open(path_frame, O_RDONLY);
    if (fd < 0) {
        free(pix);
        return -1;
    }
    size_t got = 0;
    while (got < sz) {
        ssize_t n = read(fd, pix + got, sz - got);
        if (n <= 0) break;
        got += (size_t)n;
    }
    close(fd);
    if (got < sz) {
        free(pix);
        return -1;
    }
    cairo_surface_t *surf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, w, h);
    if (cairo_surface_status(surf) != CAIRO_STATUS_SUCCESS) {
        cairo_surface_destroy(surf);
        free(pix);
        return -1;
    }
    unsigned char *dst = cairo_image_surface_get_data(surf);
    int stride = cairo_image_surface_get_stride(surf);
    for (int y = 0; y < h; y++) {
        uint8_t *srow = pix + (size_t)y * (size_t)pitch;
        uint32_t *drow = (uint32_t *)(dst + (size_t)y * (size_t)stride);
        for (int x = 0; x < w; x++) {
            uint8_t b = srow[x * 4 + 0];
            uint8_t g = srow[x * 4 + 1];
            uint8_t r = srow[x * 4 + 2];
            drow[x] = (0xFFu << 24) | ((uint32_t)r << 16) | ((uint32_t)g << 8) | b;
        }
    }
    cairo_surface_mark_dirty(surf);
    if (g_frame) cairo_surface_destroy(g_frame);
    g_frame = surf;
    free(pix);
    g_fw = w;
    g_fh = h;
    return 0;
}

static int starts_with(const char *s, const char *p) {
    size_t n = strlen(p);
    return strncmp(s, p, n) == 0;
}

static void icon_for_label(const char *lab, const char **icon, int *minus) {
    *icon = NULL;
    *minus = 0;
    if (!lab || !lab[0]) return;
    if (starts_with(lab, "Loft cut")) { *icon = "loft"; *minus = 1; return; }
    if (starts_with(lab, "Loft")) { *icon = "loft"; return; }
    if (starts_with(lab, "Cut")) { *icon = "extrude"; *minus = 1; return; }
    if (starts_with(lab, "Fillet2")) { *icon = "fillet2d"; return; }
    if (starts_with(lab, "Fillet")) { *icon = "fillet"; return; }
    if (starts_with(lab, "Chamfer")) { *icon = "chamfer"; return; }
    if (starts_with(lab, "Sketch")) { *icon = "sketch"; return; }
    if (starts_with(lab, "Body") || starts_with(lab, "Extrude")) { *icon = "extrude"; return; }
    if (starts_with(lab, "Revolve")) { *icon = "revolve"; return; }
    if (starts_with(lab, "Sweep")) { *icon = "sweep"; return; }
    if (starts_with(lab, "Rail")) { *icon = "rail"; return; }
    if (starts_with(lab, "Line")) { *icon = "line"; return; }
    if (starts_with(lab, "Circle")) { *icon = "circle"; return; }
    if (starts_with(lab, "Rect")) { *icon = "rectangle"; return; }
    if (starts_with(lab, "Point")) { *icon = "point"; return; }
    if (starts_with(lab, "Constr")) { *icon = "constraint"; return; }
    if (starts_with(lab, "Trim")) { *icon = "trim"; return; }
    if (starts_with(lab, "Arc")) { *icon = "arc"; return; }
    if (starts_with(lab, "Spline")) { *icon = "spline"; return; }
    if (starts_with(lab, "Triangle") || starts_with(lab, "Square") ||
        starts_with(lab, "Pentagon") || starts_with(lab, "Hexagon") ||
        starts_with(lab, "Octagon") || strstr(lab, "-gon")) {
        *icon = "polygon";
    }
}

static int hist_index_of(const char *lab) {
    if (!lab) return -1;
    for (int i = 0; i < g_hn; i++) {
        if (strcmp(g_hstep[i].label, lab) == 0) return i;
    }
    return -1;
}

static void on_live_chip(GtkButton *, gpointer data) {
    char cmd[32];
    snprintf(cmd, sizeof cmd, "hpick %d", GPOINTER_TO_INT(data));
    write_cmd(cmd);
}

static void rebuild_live_chips(void) {
    if (!g_chips) return;
    GList *kids = gtk_container_get_children(GTK_CONTAINER(g_chips));
    for (GList *l = kids; l; l = l->next) gtk_widget_destroy(GTK_WIDGET(l->data));
    g_list_free(kids);
    for (int i = 0; i < g_hn; i++) {
        if (i == g_hc + 1) {
            GtkWidget *mk = img_of("rollback_marker", 30, 0);
            if (mk) gtk_box_pack_start(GTK_BOX(g_chips), mk, FALSE, FALSE, 1);
        }
        GtkWidget *b = gtk_button_new();
        gtk_widget_set_name(b, i == g_hc ? "tlnow" : "tlchip");
        GtkWidget *box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 2);
        char num[16];
        snprintf(num, sizeof num, "%d", i + 1);
        gtk_box_pack_start(GTK_BOX(box), gtk_label_new(num), FALSE, FALSE, 0);
        const char *icon = NULL;
        int minus = 0;
        icon_for_label(g_hstep[i].label, &icon, &minus);
        if (icon) {
            GtkWidget *im = img_of(icon, 24, minus);
            if (im) gtk_box_pack_start(GTK_BOX(box), im, FALSE, FALSE, 0);
        }
        gtk_container_add(GTK_CONTAINER(b), box);
        char tip[160];
        snprintf(tip, sizeof tip, "%d   %.70s\nClick to roll here.", i + 1, g_hstep[i].label);
        gtk_widget_set_tooltip_text(b, tip);
        g_signal_connect(b, "clicked", G_CALLBACK(on_live_chip), GINT_TO_POINTER(i));
        if (i > g_hc) gtk_widget_set_opacity(b, 0.40);
        gtk_box_pack_start(GTK_BOX(g_chips), b, FALSE, FALSE, 0);
    }
    gtk_widget_show_all(g_chips);
    if (g_readout) {
        char rd[120];
        const char *name = (g_hn > 0 && g_hc >= 0 && g_hc < g_hn) ? g_hstep[g_hc].label : "—";
        snprintf(rd, sizeof rd, "%d / %d    %s", g_hn ? g_hc + 1 : 0, g_hn, name);
        gtk_label_set_text(GTK_LABEL(g_readout), rd);
    }
}

static void load_hist(void) {
    char raw[8192];
    raw[0] = 0;
    FILE *f = fopen(path_hist, "r");
    if (f) {
        size_t n = fread(raw, 1, sizeof raw - 1, f);
        raw[n] = 0;
        fclose(f);
    }
    if (strcmp(raw, g_hist_cache) == 0) return;
    snprintf(g_hist_cache, sizeof g_hist_cache, "%s", raw);
    int hn = 0, hc = 0;
    sscanf(raw, "%d %d", &hn, &hc);
    if (hn < 0) hn = 0;
    if (hn > 64) hn = 64;
    if (hc < 0) hc = 0;
    if (hn > 0 && hc >= hn) hc = hn - 1;
    g_hn = 0;
    const char *p = strchr(raw, '\n');
    for (int i = 0; i < hn; i++) {
        g_hstep[i].label[0] = 0;
        if (!p) break;
        p++;
        const char *s = p;
        while (*s == ' ' || *s == '*' || *s == '.' || (*s >= '0' && *s <= '9')) s++;
        const char *nl = strchr(p, '\n');
        int n = nl ? (int)(nl - s) : (int)strlen(s);
        while (n > 0 && (s[n - 1] == '\n' || s[n - 1] == '\r' || s[n - 1] == ' ')) n--;
        if (n > 79) n = 79;
        if (n > 0) memcpy(g_hstep[i].label, s, (size_t)n);
        g_hstep[i].label[n > 0 ? n : 0] = 0;
        g_hn++;
        p = nl;
        if (!nl) break;
    }
    g_hc = (g_hn == 0) ? 0 : hc;
    rebuild_live_chips();
}

static GtkWidget *g_twidget[160];

static void restyle_tree(void) {
    for (int i = 0; i < g_tn; i++) {
        GtkWidget *w = g_twidget[i];
        if (!w) continue;
        GtkStyleContext *c = gtk_widget_get_style_context(w);
        gtk_style_context_remove_class(c, "sel");
        gtk_style_context_remove_class(c, "here");
        int hi = hist_index_of(g_trow[i].label);
        if (g_trow[i].mark == '*') gtk_style_context_add_class(c, "sel");
        else if (hi >= 0 && hi == g_hc) gtk_style_context_add_class(c, "here");
        double op = 1.0;
        if (g_trow[i].hidden) op = 0.45;
        if (hi > g_hc) op = 0.40;
        gtk_widget_set_opacity(w, op);
    }
}

static void fold_key(const TRow *r, char *buf, size_t n) {
    snprintf(buf, n, "%d%c%d", r->depth, r->kind, r->id);
}

static int fold_find(const TRow *r) {
    char k[12];
    fold_key(r, k, sizeof k);
    for (int i = 0; i < g_nfold; i++) {
        if (strcmp(g_fold_key[i], k) == 0) return i;
    }
    return -1;
}

static void fold_toggle(const TRow *r) {
    int i = fold_find(r);
    if (i >= 0) {
        memmove(g_fold_key[i], g_fold_key[i + 1], (size_t)(g_nfold - i - 1) * sizeof g_fold_key[0]);
        g_nfold--;
        return;
    }
    if (g_nfold >= 96) return;
    fold_key(r, g_fold_key[g_nfold], sizeof g_fold_key[0]);
    g_nfold++;
}

static int row_shown(int i) {
    int p = g_trow[i].parent;
    int guard = 0;
    while (p >= 0 && p < g_tn && guard < 8) {
        if (fold_find(&g_trow[p]) >= 0) return 0;
        p = g_trow[p].parent;
        guard++;
    }
    return 1;
}

static void rebuild_live_tree(void);
static int tree_rebuild_queued = 0;
static gboolean tree_rebuild_idle(gpointer) {
    tree_rebuild_queued = 0;
    rebuild_live_tree();
    return G_SOURCE_REMOVE;
}

static void queue_tree_rebuild(void) {
    if (tree_rebuild_queued) return;
    tree_rebuild_queued = 1;
    g_idle_add(tree_rebuild_idle, NULL);
}

static void tree_name_ok(char *dst, size_t n, const char *src) {
    size_t o = 0;
    if (!src) src = "";
    for (; *src && o + 1 < n; src++) {
        unsigned char c = (unsigned char)*src;
        int ok = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z')
            || (c >= 'a' && c <= 'z') || c == '_' || c == '-' || c == '.';
        if (ok) dst[o++] = (char)c;
    }
    if (o == 0) snprintf(dst, n, "untitled");
    else dst[o] = 0;
}

static void on_tree_menu_edit(GtkMenuItem *, gpointer) {
    char cmd[40];
    snprintf(cmd, sizeof cmd, "tree %c %d", g_menu_kind, g_menu_id);
    write_cmd(cmd);
}

static void on_tree_menu_eye(GtkMenuItem *, gpointer) {
    char cmd[40];
    if (g_menu_kind == 'N') snprintf(cmd, sizeof cmd, "peye %d", g_menu_id);
    else snprintf(cmd, sizeof cmd, "bvis %d", g_menu_id);
    write_cmd(cmd);
}

static void on_tree_menu_name(GtkMenuItem *, gpointer) {
    const char *title = "Name this feature (type stays)";
    const char *seed = "Boss";
    char prefix[40];
    snprintf(prefix, sizeof prefix, "fname %d", g_menu_id);
    if (g_menu_kind == 'S') {
        title = "Name this sketch (Sketch_N stays)";
        seed = "Machinebase";
        snprintf(prefix, sizeof prefix, "sname %d", g_menu_id);
    } else if (g_menu_kind == 'M' || g_menu_kind == 'P') {
        title = "Name this part";
        seed = "untitled";
        snprintf(prefix, sizeof prefix, "name");
    }
    GtkWidget *dlg = gtk_dialog_new_with_buttons(
        title, GTK_WINDOW(g_win), GTK_DIALOG_MODAL,
        "Cancel", GTK_RESPONSE_CANCEL, "OK", GTK_RESPONSE_ACCEPT, NULL);
    GtkWidget *box = gtk_dialog_get_content_area(GTK_DIALOG(dlg));
    GtkWidget *ent = gtk_entry_new();
    gtk_entry_set_text(GTK_ENTRY(ent), seed);
    gtk_entry_set_activates_default(GTK_ENTRY(ent), TRUE);
    gtk_container_add(GTK_CONTAINER(box), ent);
    gtk_widget_show_all(dlg);
    gtk_dialog_set_default_response(GTK_DIALOG(dlg), GTK_RESPONSE_ACCEPT);
    if (gtk_dialog_run(GTK_DIALOG(dlg)) == GTK_RESPONSE_ACCEPT) {
        char clean[64], cmd[96];
        tree_name_ok(clean, sizeof clean, gtk_entry_get_text(GTK_ENTRY(ent)));
        snprintf(cmd, sizeof cmd, "%s %.48s", prefix, clean);
        write_cmd(cmd);
    }
    gtk_widget_destroy(dlg);
}

static void on_tree_menu_del(GtkMenuItem *, gpointer) {
    char cmd[40];
    if (g_menu_kind == 'K' || g_menu_kind == 'Y' || g_menu_kind == 'D' ||
        g_menu_kind == 'H' || g_menu_kind == 'Q') return;
    if (g_menu_kind == 'G') snprintf(cmd, sizeof cmd, "rdel %d", g_menu_id);
    else if (g_menu_kind == 'N') snprintf(cmd, sizeof cmd, "pdel %d", g_menu_id);
    else snprintf(cmd, sizeof cmd, "fdel %d", g_menu_id);
    write_cmd(cmd);
}

static void popup_tree_menu(GdkEventButton *ev, const TRow *r) {
    g_menu_kind = r->kind;
    g_menu_id = r->id;
    GtkWidget *m = gtk_menu_new();
    if (r->kind == 'N' || r->kind == 'B' || r->kind == 'R' || r->kind == 'W') {
        const char *lab = (r->kind == 'N') ? "Show / Hide plane" : "Show / Hide body";
        GtkWidget *eye = gtk_menu_item_new_with_label(lab);
        g_signal_connect(eye, "activate", G_CALLBACK(on_tree_menu_eye), NULL);
        gtk_menu_shell_append(GTK_MENU_SHELL(m), eye);
    }
    const char *labs[] = {"Edit / Modify", "Name…", "Delete feature", "Back", "Forward", NULL};
    void (*fns[])(GtkMenuItem *, gpointer) = {
        on_tree_menu_edit, on_tree_menu_name, on_tree_menu_del,
        NULL, NULL
    };
    for (int i = 0; labs[i]; i++) {
        const char *lab = labs[i];
        if (i == 2 && r->kind == 'N') lab = "Delete plane";
        GtkWidget *it = gtk_menu_item_new_with_label(lab);
        if (i == 3) g_signal_connect_swapped(it, "activate", G_CALLBACK(+[](const char *c) { write_cmd(c); }), (gpointer)"undo");
        else if (i == 4) g_signal_connect_swapped(it, "activate", G_CALLBACK(+[](const char *c) { write_cmd(c); }), (gpointer)"redo");
        else g_signal_connect(it, "activate", G_CALLBACK(fns[i]), NULL);
        gtk_menu_shell_append(GTK_MENU_SHELL(m), it);
    }
    g_signal_connect(m, "deactivate", G_CALLBACK(gtk_widget_destroy), NULL);
    gtk_widget_show_all(m);
    gtk_menu_popup_at_pointer(GTK_MENU(m), (GdkEvent *)ev);
}

static gboolean on_live_tree(GtkWidget *, GdkEventButton *ev, gpointer data) {
    int idx = GPOINTER_TO_INT(data);
    if (idx < 0 || idx >= g_tn) return TRUE;
    TRow *r = &g_trow[idx];
    if (ev->type == GDK_BUTTON_PRESS && ev->button == 3) {
        popup_tree_menu(ev, r);
        return TRUE;
    }
    if (ev->button != 1) return FALSE;
    if (ev->type != GDK_BUTTON_PRESS && ev->type != GDK_2BUTTON_PRESS) return FALSE;
    char cmd[64];
    if (ev->type == GDK_BUTTON_PRESS && r->has_child && ev->x < 18.0) {
        fold_toggle(r);
        queue_tree_rebuild();
        return TRUE;
    }
    if (ev->type == GDK_2BUTTON_PRESS) {
        snprintf(cmd, sizeof cmd, "tree %c %d", r->kind, r->id);
        write_cmd(cmd);
        return TRUE;
    }
    if (!r->has_child && ev->x < 28.0 &&
        (r->kind == 'N' || r->kind == 'B' || r->kind == 'R' || r->kind == 'W')) {
        if (r->kind == 'N') snprintf(cmd, sizeof cmd, "peye %d", r->id);
        else snprintf(cmd, sizeof cmd, "bvis %d", r->id);
        write_cmd(cmd);
        return TRUE;
    }
    snprintf(cmd, sizeof cmd, "tsel %c %d", r->kind, r->id);
    write_cmd(cmd);
    return TRUE;
}

static void rebuild_live_tree(void) {
    if (!g_tree) return;
    GList *kids = gtk_container_get_children(GTK_CONTAINER(g_tree));
    for (GList *l = kids; l; l = l->next) gtk_widget_destroy(GTK_WIDGET(l->data));
    g_list_free(kids);
    memset(g_twidget, 0, sizeof g_twidget);
    for (int i = 0; i < g_tn; i++) {
        if (!row_shown(i)) continue;
        GtkWidget *b = gtk_button_new();
        gtk_style_context_add_class(gtk_widget_get_style_context(b), "trow");
        gtk_button_set_relief(GTK_BUTTON(b), GTK_RELIEF_NONE);
        gtk_widget_set_halign(b, GTK_ALIGN_FILL);
        int depth = g_trow[i].depth;
        if (depth < 0) depth = 0;
        if (depth > 6) depth = 6;
        gtk_widget_set_margin_start(b, 6 + depth * 14);
        GtkWidget *box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
        gtk_container_add(GTK_CONTAINER(b), box);
        if (g_trow[i].has_child) {
            GtkWidget *tw = gtk_label_new(fold_find(&g_trow[i]) >= 0 ? "▶" : "▼");
            gtk_box_pack_start(GTK_BOX(box), tw, FALSE, FALSE, 0);
        }
        const char *icon = NULL;
        int minus = 0;
        icon_for_label(g_trow[i].label, &icon, &minus);
        if (icon) {
            GtkWidget *im = img_of(icon, 16, minus);
            if (im) gtk_box_pack_start(GTK_BOX(box), im, FALSE, FALSE, 0);
        }
        GtkWidget *lab = gtk_label_new(g_trow[i].label);
        gtk_label_set_xalign(GTK_LABEL(lab), 0);
        gtk_label_set_ellipsize(GTK_LABEL(lab), PANGO_ELLIPSIZE_END);
        gtk_box_pack_start(GTK_BOX(box), lab, TRUE, TRUE, 0);
        gtk_widget_set_tooltip_text(b, g_trow[i].label);
        gtk_widget_add_events(b, GDK_BUTTON_PRESS_MASK);
        g_signal_connect(b, "button-press-event", G_CALLBACK(on_live_tree), GINT_TO_POINTER(i));
        g_twidget[i] = b;
        gtk_box_pack_start(GTK_BOX(g_tree), b, FALSE, FALSE, 0);
    }
    gtk_widget_show_all(g_tree);
    restyle_tree();
}

static int eye_code(const char *lab, char *text, size_t n);

static void load_tree(void) {
    char raw[16384];
    raw[0] = 0;
    FILE *f = fopen(path_tree, "r");
    if (f) {
        size_t n = fread(raw, 1, sizeof raw - 1, f);
        raw[n] = 0;
        fclose(f);
    }
    if (strcmp(raw, g_tree_cache) == 0) {
        restyle_tree();
        return;
    }
    snprintf(g_tree_cache, sizeof g_tree_cache, "%s", raw);
    g_tn = 0;
    int stack[8];
    int have[8] = {0, 0, 0, 0, 0, 0, 0, 0};
    char *p = raw;
    while (*p && g_tn < 160) {
        char *nl = strchr(p, '\n');
        if (nl) *nl = 0;
        int depth = 0, id = 0;
        char kind = 0, mark = 0;
        char lab[80];
        lab[0] = 0;
        int n = sscanf(p, "%d %c %d %c %79[^\n]", &depth, &kind, &id, &mark, lab);
        if (n >= 4 && kind != 'P' && kind != 0) {
            char body[80];
            int eye = eye_code(lab, body, sizeof body);
            if (depth < 0) depth = 0;
            int dstack = depth;
            if (dstack > 7) dstack = 7;
            TRow *r = &g_trow[g_tn];
            r->depth = depth;
            r->kind = kind;
            r->id = id;
            r->mark = mark;
            r->hidden = (eye == 2);
            r->has_child = 0;
            r->parent = (dstack > 0 && have[dstack - 1]) ? stack[dstack - 1] : -1;
            if (r->parent >= 0) g_trow[r->parent].has_child = 1;
            snprintf(r->label, sizeof r->label, "%s", body);
            stack[dstack] = g_tn;
            have[dstack] = 1;
            for (int d = dstack + 1; d < 8; d++) have[d] = 0;
            g_tn++;
        }
        if (!nl) break;
        p = nl + 1;
    }
    rebuild_live_tree();
}

static int eye_code(const char *lab, char *text, size_t n) {
    const char *src = lab ? lab : "";
    int code = 0;
    if (src[0] == '+' && src[1] == ' ') {
        code = 1;
        src += 2;
    } else if (src[0] == '-' && src[1] == ' ') {
        code = 2;
        src += 2;
    }
    if (text && n) snprintf(text, n, "%s", src);
    return code;
}

static void show_notice_card(int pulse) {
    if (!g_card_lab || !g_card_box) return;
    int kind = notice_kind(g_notice);
    GtkStyleContext *ctx = gtk_widget_get_style_context(g_card_box);
    if (g_ok_timer) {
        g_source_remove(g_ok_timer);
        g_ok_timer = 0;
    }
    /* A prompt stays on the status line. The card is an outcome. */
    if (kind == 0) {
        g_card = 0;
        g_card_ok = 0;
        gtk_style_context_remove_class(ctx, "ok");
        gtk_widget_hide(g_card_box);
        refresh_status();
        return;
    }
    snprintf(g_err, sizeof g_err, "%.230s", g_notice);
    gtk_label_set_text(GTK_LABEL(g_card_lab), g_notice);
    g_card_ok = (kind == 2);
    if (g_card_ok) gtk_style_context_add_class(ctx, "ok");
    else gtk_style_context_remove_class(ctx, "ok");
    if (g_card_ico) {
        if (g_card_ok) gtk_widget_hide(g_card_ico);
        else gtk_widget_show(g_card_ico);
    }
    gtk_widget_show(g_card_box);
    g_card = 1;
    if (g_card_ok) g_ok_timer = g_timeout_add(2500, ok_timeout, NULL);
    if (pulse) {
        gtk_style_context_add_class(ctx, "pulse");
        g_timeout_add(480, pulse_off, NULL);
    }
    refresh_status();
}

static void poll_notice(void) {
    char nt[512];
    read_line_file(path_notice, nt, sizeof nt);
    struct stat st;
    time_t mt = 0;
    if (stat(path_notice, &st) == 0) mt = st.st_mtime;
    if (!nt[0]) {
        g_notice[0] = 0;
        g_notice_mt = 0;
        if (g_card) hide_card();
        return;
    }
    int changed = strcmp(nt, g_notice) != 0;
    int newer = mt != g_notice_mt;
    if (!changed && !newer) return;
    int pulse = !changed && newer;
    snprintf(g_notice, sizeof g_notice, "%s", nt);
    g_notice_mt = mt;
    show_notice_card(pulse);
}

struct DimField {
    char key[8];
    char val[40];
    int active;
};
struct DimCard {
    char kind[16];
    DimField f[4];
    int n;
};

static int parse_dimhud(const char *s, DimCard *d) {
    memset(d, 0, sizeof *d);
    if (!s || !s[0]) return 0;
    const char *p = s;
    int ki = 0;
    while (*p && *p != ' ' && ki < 15) d->kind[ki++] = *p++;
    while (*p) {
        while (*p == ' ') p++;
        if (!*p) break;
        int br = 0;
        if (*p == '[') { br = 1; p++; }
        char k[8];
        int n = 0;
        while (*p && *p != '=' && *p != ' ' && *p != ']' && n < 7) k[n++] = *p++;
        k[n] = 0;
        if (*p != '=') {
            while (*p && *p != ' ' && *p != ']') p++;
            if (*p == ']') p++;
            continue;
        }
        p++;
        char v[24];
        n = 0;
        while (*p && *p != ' ' && *p != ']' && n < 23) v[n++] = *p++;
        v[n] = 0;
        if (*p == ']') p++;
        if (d->n < 4 && k[0]) {
            snprintf(d->f[d->n].key, sizeof d->f[0].key, "%s", k);
            snprintf(d->f[d->n].val, sizeof d->f[0].val, "%s", v);
            d->f[d->n].active = br;
            d->n++;
        }
    }
    return d->n > 0 || d->kind[0];
}

static void hud_seed_from_card(void) {
    DimCard card;
    if (g_dim_kind != 0) return;
    if (!g_dimhud[0] || !parse_dimhud(g_dimhud, &card)) {
        g_dimn = 0;
        g_dimbuf[0] = 0;
        g_dim_sel = 0;
        return;
    }
    const char *v = "";
    for (int i = 0; i < card.n; i++) {
        if (card.f[i].active) { v = card.f[i].val; break; }
    }
    if (!v[0] || strcmp(v, "_") == 0) {
        g_dimn = 0;
        g_dimbuf[0] = 0;
        g_dim_sel = 0;
        return;
    }
    for (const char *q = v; *q; q++) {
        if (*q != '-' && *q != '.' && (*q < '0' || *q > '9')) {
            g_dimn = 0;
            g_dimbuf[0] = 0;
            g_dim_sel = 0;
            return;
        }
    }
    snprintf(g_dimbuf, sizeof g_dimbuf, "%s", v);
    g_dimn = (int)strlen(g_dimbuf);
    g_dim_sel = 1;
}

static void hud_clear_typein(void) {
    g_dimn = 0;
    g_dimbuf[0] = 0;
    g_dim_sel = 0;
    g_dim_kind = 0;
    g_ang_axis = 0;
    g_ang_field = 0;
    g_ang_src = 0;
    g_ang_hold = 0;
    g_ang_hold_gen = 0;
    g_hud_idle = 0;
}

static int hud_active(void) {
    return g_dimhud[0] || g_dim_kind != 0 || g_dimn > 0 || g_dim_sel;
}

static void hud_ang_live(void) {
    if (g_dim_kind != 2) return;
    char cmd[64];
    /* A picked hinge stays. plane_anglive would drop it back to a letter. */
    if (g_ang_src != 0 || g_ang_hold) {
        snprintf(cmd, sizeof cmd, "plane_angdeg %s", g_dimbuf[0] ? g_dimbuf : "0");
    } else {
        const char *ax = "X";
        if (g_ang_axis == 1) ax = "Y";
        else if (g_ang_axis == 2) ax = "Z";
        snprintf(cmd, sizeof cmd, "plane_anglive %s %s", g_dimbuf[0] ? g_dimbuf : "0", ax);
    }
    write_cmd(cmd);
}

static int hud_is_enter(guint keyval) {
    return keyval == GDK_KEY_Return || keyval == GDK_KEY_KP_Enter || keyval == GDK_KEY_ISO_Enter;
}

static void hud_commit(void) {
    char cmd[64];
    cmd[0] = 0;
    if (g_dim_kind == 1) {
        snprintf(cmd, sizeof cmd, "plane_off %s", g_dimbuf[0] ? g_dimbuf : "20");
    } else if (g_dim_kind == 2) {
        const char *deg = g_dimbuf[0] ? g_dimbuf : "0";
        if (g_ang_src != 0 || g_ang_hold) {
            snprintf(cmd, sizeof cmd, "plane_angdeg %s", deg);
            write_cmd(cmd);
            write_cmd("plane_angcommit");
            cmd[0] = 0;
        } else {
            const char *ax = "X";
            if (g_ang_axis == 1) ax = "Y";
            else if (g_ang_axis == 2) ax = "Z";
            snprintf(cmd, sizeof cmd, "plane_ang %s %s", deg, ax);
        }
    } else if (g_dimbuf[0] == 'n' || g_dimbuf[0] == 'N') {
        snprintf(cmd, sizeof cmd, "nsides %s", g_dimbuf + 1);
    } else if (g_dimbuf[0] == 's' || g_dimbuf[0] == 'S') {
        snprintf(cmd, sizeof cmd, "side %s", g_dimbuf + 1);
    } else {
        if (g_dimn > 0 && g_dimbuf[0] && !g_dim_sel) {
            snprintf(cmd, sizeof cmd, "dim %s", g_dimbuf);
            write_cmd(cmd);
        }
        if (g_dimhud[0]) write_cmd("hudok");
        hud_clear_typein();
        if (g_da) gtk_widget_queue_draw(g_da);
        return;
    }
    if (cmd[0]) write_cmd(cmd);
    hud_clear_typein();
    if (g_da) gtk_widget_queue_draw(g_da);
}

static int hud_only_enum(void) {
    DimCard card;
    if (!g_dimhud[0] || !parse_dimhud(g_dimhud, &card)) return 0;
    if (card.n != 1) return 0;
    for (int i = 0; i < card.n; i++) {
        if (card.f[i].active) {
            char k0 = card.f[i].key[0];
            if (k0 == 'S' || k0 == 'O') return 1;
        }
    }
    return 0;
}

static int hud_active_is_enum(void) {
    DimCard card;
    if (!g_dimhud[0] || !parse_dimhud(g_dimhud, &card)) return 0;
    for (int i = 0; i < card.n; i++) {
        if (card.f[i].active) {
            char k0 = card.f[i].key[0];
            return k0 == 'S' || k0 == 'O';
        }
    }
    return 0;
}

static void hud_flush_typein(void) {
    if (g_dimn > 0 && !g_dim_sel && g_dimbuf[0]) {
        char cmd[64];
        snprintf(cmd, sizeof cmd, "dim %s", g_dimbuf);
        write_cmd(cmd);
    }
}

static void hud_nav(const char *cmd) {
    hud_flush_typein();
    g_dimn = 0;
    g_dimbuf[0] = 0;
    g_dim_sel = 0;
    write_cmd(cmd);
    g_hud_idle = 0;
    if (g_da) gtk_widget_queue_draw(g_da);
}

static int hud_digit_char(guint keyval) {
    if (keyval >= GDK_KEY_0 && keyval <= GDK_KEY_9) return (int)('0' + (keyval - GDK_KEY_0));
    if (keyval >= GDK_KEY_KP_0 && keyval <= GDK_KEY_KP_9) return (int)('0' + (keyval - GDK_KEY_KP_0));
    return -1;
}

static void dim_label_unit(const char *kind, const char *key, const char **lab, const char **unit) {
    *lab = key;
    *unit = "";
    if (key[0] == 'N') { *lab = "Sides"; *unit = ""; }
    else if (key[0] == 'D') {
        if ((kind[0] == 'C' && kind[1] == 'H') || kind[0] == 'A' || kind[0] == 'L') {
            *lab = "Distance"; *unit = "mm";
        } else { *lab = "Diameter"; *unit = "mm"; }
    }
    else if (key[0] == 'A' && key[1] == 'X') { *lab = "Axis"; *unit = ""; }
    else if (key[0] == 'A') { *lab = "Angle"; *unit = "deg"; }
    else if (key[0] == 'R' && key[1] == 'A') { *lab = "Rail"; *unit = ""; }
    else if (key[0] == 'R') { *lab = "Radius"; *unit = "mm"; }
    else if (key[0] == 'S' && key[1] == 'O') { *lab = "Source"; *unit = ""; }
    else if (key[0] == 'S' && key[1] == 'E') { *lab = "Pick"; *unit = ""; }
    else if (key[0] == 'W') { *lab = "Width"; *unit = "mm"; }
    else if (key[0] == 'H') { *lab = "Height"; *unit = "mm"; }
    else if (key[0] == 'O') { *lab = "Operation"; *unit = ""; }
    else if (key[0] == 'T' && key[1] == 'O') { *lab = "Tool"; *unit = ""; }
    else if (key[0] == 'P' && key[1] == 'A') { *lab = "Path"; *unit = ""; }
    else if (key[0] == 'X') { *lab = "X"; *unit = "mm"; }
    else if (key[0] == 'Y') { *lab = "Y"; *unit = "mm"; }
    else if (key[0] == 'U') { *lab = "U"; *unit = "mm"; }
    else if (key[0] == 'V') { *lab = "V"; *unit = "mm"; }
    else if (key[0] == 'L') {
        if (kind[0] == 'P') { *lab = "Side"; *unit = "mm"; }
        else { *lab = "Length"; *unit = "mm"; }
    }
}

static const char *hud_title_of(const char *kind) {
    if (!kind || !kind[0]) return "DIM";
    if (strcmp(kind, "POLY") == 0) return "POLYGON";
    if (strcmp(kind, "LINE") == 0) return "LINE";
    if (strcmp(kind, "CIRC") == 0) return "CIRCLE";
    if (strcmp(kind, "RECT") == 0) return "RECTANGLE";
    if (strcmp(kind, "FILLET") == 0) return "FILLET";
    if (strcmp(kind, "CHAMFER") == 0) return "CHAMFER";
    if (strcmp(kind, "EXTRUDE") == 0 || strcmp(kind, "PAD") == 0) return "EXTRUDE";
    if (strcmp(kind, "CSTR") == 0) return "CONSTRAINT";
    if (strcmp(kind, "ABS") == 0) return "ABSOLUTE  (origin)";
    if (strcmp(kind, "REL") == 0) return "RELATIVE  (geometry)";
    if (strcmp(kind, "OFFSET") == 0) return "OFFSET PLANE";
    if (strcmp(kind, "ANGLE") == 0) return "ANGLE PLANE";
    return kind;
}

/* Builds the card the same way the product shell does, and remembers row boxes. */
static int hud_fill_card(DimCard *card) {
    memset(card, 0, sizeof *card);
    if (g_dim_kind == 1) {
        snprintf(card->kind, sizeof card->kind, "OFFSET");
        snprintf(card->f[0].key, sizeof card->f[0].key, "OFF");
        snprintf(card->f[0].val, sizeof card->f[0].val, "%s", g_dimbuf[0] ? g_dimbuf : "");
        card->f[0].active = 1;
        card->n = 1;
        return 1;
    }
    if (g_dim_kind == 2) {
        const char *ax = "X";
        if (g_ang_axis == 1) ax = "Y";
        else if (g_ang_axis == 2) ax = "Z";
        snprintf(card->kind, sizeof card->kind, "ANGLE");
        snprintf(card->f[0].key, sizeof card->f[0].key, "AX");
        snprintf(card->f[0].val, sizeof card->f[0].val, "%s", ax);
        card->f[0].active = g_ang_field == 0;
        snprintf(card->f[1].key, sizeof card->f[1].key, "A");
        snprintf(card->f[1].val, sizeof card->f[1].val, "%s", g_dimbuf[0] ? g_dimbuf : "0");
        card->f[1].active = g_ang_field != 0;
        const char *srcw = "letter";
        if (g_ang_hold && g_ang_src == 0) srcw = "pick";
        else if (g_ang_src == 1) srcw = "axis";
        else if (g_ang_src == 2) srcw = "edge";
        else if (g_ang_src == 3) srcw = "point";
        snprintf(card->f[2].key, sizeof card->f[2].key, "SO");
        snprintf(card->f[2].val, sizeof card->f[2].val, "%s", srcw);
        card->n = 3;
        return 1;
    }
    if (g_dimhud[0] && parse_dimhud(g_dimhud, card)) return 1;
    return 0;
}

static void draw_hud(cairo_t *cr) {
    g_hud_h = 0;
    g_hud_rows = 0;
    if (!hud_active()) return;
    DimCard card;
    if (!hud_fill_card(&card)) {
        snprintf(card.kind, sizeof card.kind, "DIM");
        snprintf(card.f[0].key, sizeof card.f[0].key, "L");
        card.f[0].active = 1;
        card.n = 1;
    }
    const int pad = 14, row_h = 30, title_h = 26, hint_h = 22, card_w = 292;
    int card_h = pad + title_h + card.n * row_h + hint_h + pad;
    int x = g_ox + 16;
    int y = g_oy + 16;
    if (x < 8) x = 8;
    if (y < 8) y = 8;
    g_hud_x = x;
    g_hud_y = y;
    g_hud_w = card_w;
    g_hud_h = card_h;
    g_hud_rows = card.n;
    g_hud_row0 = y + pad + title_h;
    g_hud_rowh = row_h;

    cairo_set_source_rgb(cr, 0.07, 0.09, 0.12);
    cairo_rectangle(cr, x, y, card_w, card_h);
    cairo_fill(cr);
    cairo_set_source_rgb(cr, 1.0, 0.82, 0.16);
    cairo_set_line_width(cr, 1.6);
    cairo_rectangle(cr, x + 0.5, y + 0.5, card_w - 1, card_h - 1);
    cairo_stroke(cr);

    cairo_select_font_face(cr, "sans-serif", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_BOLD);
    cairo_set_font_size(cr, 17);
    cairo_set_source_rgb(cr, 1.0, 0.88, 0.30);
    cairo_move_to(cr, x + pad, y + pad + 16);
    cairo_show_text(cr, hud_title_of(card.kind));

    for (int i = 0; i < card.n; i++) {
        int ry = y + pad + title_h + i * row_h;
        const char *lab = card.f[i].key;
        const char *unit = "";
        dim_label_unit(card.kind, card.f[i].key, &lab, &unit);
        int act = card.f[i].active;
        if (act) {
            cairo_set_source_rgb(cr, 0.16, 0.18, 0.10);
            cairo_rectangle(cr, x + 6, ry, card_w - 12, row_h - 3);
            cairo_fill(cr);
            cairo_set_source_rgb(cr, 1.0, 0.82, 0.16);
            cairo_rectangle(cr, x + 6, ry, 4, row_h - 3);
            cairo_fill(cr);
        }
        cairo_select_font_face(cr, "sans-serif", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_BOLD);
        cairo_set_font_size(cr, 16);
        cairo_set_source_rgb(cr, act ? 1.0 : 0.70, act ? 0.95 : 0.73, act ? 0.70 : 0.76);
        cairo_move_to(cr, x + pad + 8, ry + 20);
        cairo_show_text(cr, lab);

        const char *shown = card.f[i].val;
        int letters = 0;
        for (const char *q = card.f[i].val; *q; q++) {
            if ((*q >= 'A' && *q <= 'Z') || (*q >= 'a' && *q <= 'z')) letters = 1;
        }
        if (act && !letters && (g_dimn > 0 || g_dim_sel)) shown = g_dimbuf;
        int empty = (!shown[0] || strcmp(shown, "_") == 0);
        char rhs[48];
        if (act) snprintf(rhs, sizeof rhs, empty ? "=  ??" : "=  %s", empty ? "" : shown);
        else snprintf(rhs, sizeof rhs, empty ? "   —" : "   %s", empty ? "" : shown);
        cairo_move_to(cr, x + 118, ry + 20);
        cairo_show_text(cr, rhs);
        if (unit[0] && !(act && empty)) {
            cairo_text_extents_t te;
            cairo_text_extents(cr, rhs, &te);
            cairo_select_font_face(cr, "sans-serif", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_NORMAL);
            cairo_set_font_size(cr, 13);
            cairo_set_source_rgb(cr, 0.62, 0.66, 0.70);
            cairo_move_to(cr, x + 118 + te.x_advance + 8, ry + 20);
            cairo_show_text(cr, unit);
        }
        if (act && g_hud_blink) {
            cairo_text_extents_t te;
            cairo_select_font_face(cr, "sans-serif", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_BOLD);
            cairo_set_font_size(cr, 16);
            cairo_text_extents(cr, rhs, &te);
            cairo_set_source_rgb(cr, 1.0, 0.90, 0.25);
            cairo_rectangle(cr, x + 118 + (int)te.x_advance + 3, ry + 5, 2, 18);
            cairo_fill(cr);
        }
    }
    cairo_select_font_face(cr, "sans-serif", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_NORMAL);
    cairo_set_font_size(cr, 11);
    cairo_set_source_rgb(cr, 0.55, 0.60, 0.66);
    cairo_move_to(cr, x + pad, y + card_h - pad + 2);
    if (g_dim_kind == 2)
        cairo_show_text(cr, "click a row    Left/Right axis    Enter apply");
    else
        cairo_show_text(cr, "click a row    Tab next    Left/Right change    Enter apply");
}

/* -1 miss, -2 on the card but not a row, else the row index. Widget coordinates. */
static int hud_row_at(int wx, int wy) {
    if (g_hud_h <= 0) return -1;
    if (wx < g_hud_x || wy < g_hud_y || wx >= g_hud_x + g_hud_w || wy >= g_hud_y + g_hud_h)
        return -1;
    int rel = wy - g_hud_row0;
    if (rel < 0 || g_hud_rows < 1) return -2;
    int i = rel / g_hud_rowh;
    if (i < 0 || i >= g_hud_rows) return -2;
    return i;
}

static int hud_row_active(int i) {
    DimCard card;
    if (g_dim_kind == 2) {
        if (i == 0) return g_ang_field == 0;
        if (i == 1) return g_ang_field != 0;
        return 0;
    }
    if (!hud_fill_card(&card)) return 0;
    if (i < 0 || i >= card.n) return 0;
    return card.f[i].active;
}

static int hud_row_is_enum(int i) {
    DimCard card;
    if (g_dim_kind != 0) return 0;
    if (!parse_dimhud(g_dimhud, &card)) return 0;
    if (i < 0 || i >= card.n) return 0;
    char k0 = card.f[i].key[0];
    return k0 == 'S' || k0 == 'O';
}

static void hud_select_row(int i) {
    if (i < 0) return;
    g_hud_idle = 0;
    if (g_dim_kind == 2) {
        if (i == 0 && g_ang_field == 0) {
            g_ang_axis = (g_ang_axis + 1) % 3;
            g_ang_src = 0;
            g_ang_hold = 0;
            hud_ang_live();
        } else if (i == 0 || i == 1) {
            g_ang_field = (i == 0) ? 0 : 1;
        }
        if (g_da) gtk_widget_queue_draw(g_da);
        return;
    }
    DimCard card;
    if (!parse_dimhud(g_dimhud, &card) || card.n < 1) return;
    if (i >= card.n) return;
    if (hud_row_active(i) && hud_row_is_enum(i)) {
        hud_nav("hright");
        return;
    }
    int cur = 0;
    for (int k = 0; k < card.n; k++) if (card.f[k].active) cur = k;
    int steps = (i - cur + card.n) % card.n;
    for (int s = 0; s < steps && s < 6; s++) hud_nav("htab");
}

static void load_palette(void) {
    g_pie_n = 0;
    FILE *f = fopen(path_cmds, "r");
    if (f) {
        char line[80];
        while (g_pie_n < 12 && fgets(line, sizeof line, f)) {
            char *bar = strchr(line, '|');
            if (!bar) continue;
            *bar++ = 0;
            size_t L = strlen(bar);
            while (L && (bar[L - 1] == '\n' || bar[L - 1] == '\r')) bar[--L] = 0;
            snprintf(g_pie_cmd[g_pie_n], sizeof g_pie_cmd[0], "%.39s", line);
            snprintf(g_pie_lab[g_pie_n], sizeof g_pie_lab[0], "%.39s", bar);
            g_pie_n++;
        }
        fclose(f);
    }
    if (g_pie_n < 1) {
        static const char *fb[][2] = {
            {"cancel", "Cancel"}, {"tool_line", "Line"}, {"tool_circ", "Circle"},
            {"tool_poly6", "Polygon"}, {"tool_pick", "Pick"}, {"ontop", "Sketch Face"},
            {"sketch_pln", "Sketch Plane"}, {"repad", "Pad"}, {"iso", "ISO"},
        };
        for (int i = 0; i < 9; i++) {
            snprintf(g_pie_cmd[i], sizeof g_pie_cmd[0], "%s", fb[i][0]);
            snprintf(g_pie_lab[i], sizeof g_pie_lab[0], "%s", fb[i][1]);
        }
        g_pie_n = 9;
    }
}

static int pie_pick_at(int x, int y) {
    if (!g_pie_on || g_pie_n < 1) return -1;
    double dx = x - g_pie_cx;
    double dy = y - g_pie_cy;
    double d = hypot(dx, dy);
    if (d < 22.0 || d > 110.0) return -1;
    double ang = atan2(dy, dx);
    if (ang < 0) ang += 2 * M_PI;
    int i = (int)(ang / (2 * M_PI) * g_pie_n);
    if (i < 0) i = 0;
    if (i >= g_pie_n) i = g_pie_n - 1;
    return i;
}

static int pie_fill_variants(const char *cmd) {
    g_pie_vn = 0;
    g_pie_vhit = -1;
    struct PieVar { const char *c; const char *l; };
    const PieVar *v = NULL;
    int n = 0;
    static const PieVar linev[] = {
        {"tool_line", "Line"}, {"tool_rect", "2-Point Rect"},
        {"tool_rectc", "Center Rect"}, {"tool_rect3", "3-Point Rect"},
    };
    static const PieVar circv[] = {
        {"tool_circ", "Center Radius"}, {"tool_circ2", "2-Point Circle"},
        {"tool_circ3", "3-Point Circle"}, {"tool_arc3", "3-Point Arc"},
        {"tool_arc2", "2-Point Arc"}, {"tool_arc", "Center Arc"},
    };
    static const PieVar polyv[] = {
        {"pmode 0", "Center"}, {"pmode 1", "2-Point"}, {"pmode 2", "3-Point"},
        {"tool_poly3", "Triangle"}, {"tool_poly4", "Square"},
        {"tool_poly6", "Hexagon"}, {"tool_poly8", "Octagon"},
    };
    if (strcmp(cmd, "tool_line") == 0) { v = linev; n = 4; }
    else if (strcmp(cmd, "tool_circ") == 0) { v = circv; n = 6; }
    else if (strcmp(cmd, "tool_poly6") == 0) { v = polyv; n = 7; }
    for (int i = 0; i < n && i < 8; i++) {
        snprintf(g_pie_vcmd[i], sizeof g_pie_vcmd[0], "%s", v[i].c);
        snprintf(g_pie_vlab[i], sizeof g_pie_vlab[0], "%s", v[i].l);
        g_pie_vn++;
    }
    return g_pie_vn;
}

static void pie_submenu_rect(int *ox, int *oy, int *vw, int *vh) {
    GtkAllocation al;
    gtk_widget_get_allocation(g_da, &al);
    const double R1 = 96;
    double am = (2 * M_PI * (g_pie_sub + 0.5)) / (g_pie_n > 0 ? g_pie_n : 1);
    *vw = 148;
    *vh = g_pie_vn * 22 + 6;
    *ox = (int)(g_pie_cx + cos(am) * (R1 + 12));
    *oy = (int)(g_pie_cy + sin(am) * (R1 + 12) - g_pie_vn * 11);
    if (*ox + *vw > al.width) *ox = g_pie_cx - *vw - (int)(R1 + 12);
    if (*oy < 4) *oy = 4;
}

static int pie_var_hit_at(int x, int y) {
    if (!g_pie_on || g_pie_sub < 0 || g_pie_vn < 1) return -1;
    int ox, oy, vw, vh;
    pie_submenu_rect(&ox, &oy, &vw, &vh);
    if (x < ox || y < oy || x >= ox + vw || y >= oy + vh) return -1;
    int i = (y - oy - 3) / 22;
    if (i < 0) i = 0;
    if (i >= g_pie_vn) i = g_pie_vn - 1;
    return i;
}

static void pie_close(void) {
    g_pie_on = 0;
    g_pie_sub = -1;
    g_pie_vn = 0;
    g_pie_vhit = -1;
}

static int pie_activate(int slice) {
    if (slice < 0 || slice >= g_pie_n) return 0;
    if (pie_fill_variants(g_pie_cmd[slice]) > 0) {
        g_pie_sub = slice;
        g_pie_hit = slice;
        return 0;
    }
    write_cmd(g_pie_cmd[slice]);
    pie_close();
    return 1;
}

static void draw_pie(cairo_t *cr) {
    if (!g_pie_on || g_pie_n < 1) return;
    const double R0 = 28, R1 = 96;
    for (int i = 0; i < g_pie_n; i++) {
        double a0 = (2 * M_PI * i) / g_pie_n;
        double a1 = (2 * M_PI * (i + 1)) / g_pie_n;
        cairo_move_to(cr, g_pie_cx + cos(a0) * R0, g_pie_cy + sin(a0) * R0);
        cairo_arc(cr, g_pie_cx, g_pie_cy, R1, a0, a1);
        cairo_arc_negative(cr, g_pie_cx, g_pie_cy, R0, a1, a0);
        cairo_close_path(cr);
        if (i == g_pie_hit) cairo_set_source_rgb(cr, 0.08, 0.78, 0.78);
        else cairo_set_source_rgb(cr, 0.10, 0.12, 0.16);
        cairo_fill_preserve(cr);
        cairo_set_source_rgb(cr, 0.95, 0.97, 1.0);
        cairo_set_line_width(cr, 1.2);
        cairo_stroke(cr);
        double am = 0.5 * (a0 + a1);
        cairo_text_extents_t te;
        cairo_select_font_face(cr, "sans-serif", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_BOLD);
        cairo_set_font_size(cr, 11);
        cairo_text_extents(cr, g_pie_lab[i], &te);
        cairo_set_source_rgb(cr, 1, 1, 1);
        cairo_move_to(cr, g_pie_cx + cos(am) * 62 - te.width * 0.5, g_pie_cy + sin(am) * 62 + te.height * 0.35);
        cairo_show_text(cr, g_pie_lab[i]);
    }
    cairo_set_source_rgb(cr, 0.07, 0.08, 0.10);
    cairo_arc(cr, g_pie_cx, g_pie_cy, 22, 0, 2 * M_PI);
    cairo_fill(cr);
    cairo_set_source_rgb(cr, 0.95, 0.97, 1.0);
    cairo_set_font_size(cr, 10);
    cairo_text_extents_t te;
    cairo_text_extents(cr, "ESC", &te);
    cairo_move_to(cr, g_pie_cx - te.width * 0.5, g_pie_cy + te.height * 0.35);
    cairo_show_text(cr, "ESC");
    if (g_pie_sub >= 0 && g_pie_vn > 0) {
        int lx, ly, vw, vh;
        pie_submenu_rect(&lx, &ly, &vw, &vh);
        cairo_set_source_rgb(cr, 0.08, 0.10, 0.14);
        cairo_rectangle(cr, lx, ly, vw, vh);
        cairo_fill_preserve(cr);
        cairo_set_source_rgb(cr, 0.95, 0.97, 1.0);
        cairo_set_line_width(cr, 1.2);
        cairo_stroke(cr);
        for (int vi = 0; vi < g_pie_vn; vi++) {
            int yy = ly + 3 + vi * 22;
            if (vi == g_pie_vhit) {
                cairo_set_source_rgb(cr, 0.08, 0.78, 0.78);
                cairo_rectangle(cr, lx + 2, yy, vw - 4, 20);
                cairo_fill(cr);
                cairo_set_source_rgb(cr, 0.04, 0.08, 0.10);
            } else {
                cairo_set_source_rgb(cr, 1, 1, 1);
            }
            cairo_set_font_size(cr, 11);
            cairo_move_to(cr, lx + 8, yy + 14);
            cairo_show_text(cr, g_pie_vlab[vi]);
        }
    }
}

static void draw_live(cairo_t *cr, int W, int H) {
    cairo_set_source_rgb(cr, 0.07, 0.09, 0.12);
    cairo_paint(cr);
    g_ox = 0;
    g_oy = 0;
    if (g_frame && g_fw > 0 && g_fh > 0) {
        if (W > g_fw) g_ox = (W - g_fw) / 2;
        if (H > g_fh) g_oy = (H - g_fh) / 2;
        cairo_set_source_surface(cr, g_frame, g_ox, g_oy);
        cairo_paint(cr);
    } else {
        cairo_set_source_rgb(cr, 0.61, 0.67, 0.75);
        cairo_select_font_face(cr, "Sans", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_NORMAL);
        cairo_set_font_size(cr, 14);
        cairo_move_to(cr, 24, 40);
        cairo_show_text(cr, "Waiting for the model frame.");
    }
    draw_pie(cr);
    draw_hud(cr);
}

static void live_command(Act *a) {
    if (!a->cmd || !a->cmd[0]) return;
    if (strcmp(a->cmd, "plane_off") == 0) {
        g_dim_kind = 1;
        g_dimn = 0;
        g_dimbuf[0] = 0;
        g_dim_sel = 0;
        write_cmd("plane_off");
    } else if (strcmp(a->cmd, "plane_ang") == 0) {
        g_dim_kind = 2;
        g_ang_axis = 0;
        g_ang_field = 1;
        g_ang_src = 0;
        g_ang_hold = 0;
        g_ang_hold_gen = 0;
        g_dimn = 0;
        g_dimbuf[0] = 0;
        g_dim_sel = 0;
        write_cmd("plane_ang");
    } else {
        write_cmd(a->cmd);
    }
    if (g_da) {
        gtk_widget_grab_focus(g_da);
        gtk_widget_queue_draw(g_da);
    }
}

static gboolean live_button(GdkEventButton *e) {
    int fx = (int)e->x - g_ox;
    int fy = (int)e->y - g_oy;
    if (e->type == GDK_BUTTON_PRESS && e->button == 3) {
        if (g_pie_on) {
            int v = pie_var_hit_at((int)e->x, (int)e->y);
            if (v >= 0) {
                write_cmd(g_pie_vcmd[v]);
                pie_close();
            } else {
                int h = pie_pick_at((int)e->x, (int)e->y);
                if (h >= 0) pie_activate(h);
                else pie_close();
            }
        } else {
            g_pie_on = 1;
            g_pie_cx = (int)e->x;
            g_pie_cy = (int)e->y;
            g_pie_hit = -1;
            g_pie_sub = -1;
            g_pie_vn = 0;
            g_pie_vhit = -1;
            load_palette();
        }
        if (g_da) gtk_widget_queue_draw(g_da);
        return TRUE;
    }
    if (e->type == GDK_BUTTON_RELEASE && e->button == 3 && g_pie_on) {
        if (g_pie_sub >= 0) {
            int v = pie_var_hit_at((int)e->x, (int)e->y);
            if (v >= 0) {
                write_cmd(g_pie_vcmd[v]);
                pie_close();
            }
        } else if (g_pie_hit >= 0) {
            pie_activate(g_pie_hit);
        } else {
            pie_close();
        }
        if (g_da) gtk_widget_queue_draw(g_da);
        return TRUE;
    }
    if (e->type == GDK_BUTTON_PRESS && e->button == 1 && g_pie_on) {
        int v = pie_var_hit_at((int)e->x, (int)e->y);
        if (v >= 0) write_cmd(g_pie_vcmd[v]);
        else {
            int h = pie_pick_at((int)e->x, (int)e->y);
            if (h >= 0) {
                pie_activate(h);
                if (g_da) gtk_widget_queue_draw(g_da);
                return TRUE;
            }
        }
        pie_close();
        if (g_da) gtk_widget_queue_draw(g_da);
        return TRUE;
    }
    if (e->type == GDK_BUTTON_PRESS && e->button == 1) {
        int row = hud_row_at((int)e->x, (int)e->y);
        if (row != -1) {
            if (row >= 0) hud_select_row(row);
            if (g_da) gtk_widget_queue_draw(g_da);
            return TRUE;
        }
    }
    if (e->type == GDK_BUTTON_PRESS && e->button == 2) {
        g_mmb = 1;
        g_last_fx = fx;
        g_last_fy = fy;
        return TRUE;
    }
    if (e->type == GDK_BUTTON_RELEASE && e->button == 2) {
        g_mmb = 0;
        return TRUE;
    }
    if (e->type == GDK_BUTTON_PRESS && e->button == 1) {
        g_dragging = 1;
        g_moved = 0;
        g_down_fx = g_last_fx = fx;
        g_down_fy = g_last_fy = fy;
        g_click_sh = click_multi_mask(e->state);
        write_cmd("down 1");
        return TRUE;
    }
    if (e->type == GDK_BUTTON_RELEASE && e->button == 1 && g_dragging) {
        int mode = 0, tool = 0, nclick = 0;
        read_tool_state(&mode, &tool, &nclick);
        int adx = abs(fx - g_down_fx), ady = abs(fy - g_down_fy);
        g_dragging = 0;
        write_cmd("down 0");
        if (mode == 0 && tool == 22 && nclick == 3) {
            char cmd[64];
            snprintf(cmd, sizeof cmd, "rhover %d %d", fx, fy);
            write_cmd(cmd);
        }
        if (mode == 1) {
            if (!tool_is_select(tool) && g_moved && (adx >= 3 || ady >= 3) && nclick == 0 && !g_have_anchor)
                return TRUE;
            if (g_fw > 0 && g_fh > 0) {
                int cx = (g_moved && (adx >= 3 || ady >= 3)) ? fx : g_down_fx;
                int cy = (g_moved && (adx >= 3 || ady >= 3)) ? fy : g_down_fy;
                if (cx >= 0 && cy >= 0 && cx < g_fw && cy < g_fh) {
                    char cmd[64];
                    int sh = click_multi_mask(e->state);
                    if (g_click_sh) sh = 1;
                    snprintf(cmd, sizeof cmd, "click %d %d %d", cx, cy, sh);
                    write_cmd(cmd);
                    if (!tool_is_select(tool)) g_have_anchor = 1;
                }
            }
        } else if (!g_moved && adx < 4) {
            if (g_fw > 0 && g_fh > 0 && g_down_fx >= 0 && g_down_fy >= 0 &&
                g_down_fx < g_fw && g_down_fy < g_fh) {
                char cmd[64];
                if (g_dim_kind == 2) {
                    g_ang_hold = 1;
                    g_ang_hold_gen = g_last_gen;
                    snprintf(cmd, sizeof cmd, "plane_angpick %d %d", g_down_fx, g_down_fy);
                    write_cmd(cmd);
                } else {
                    int sh = click_multi_mask(e->state);
                    if (g_click_sh) sh = 1;
                    snprintf(cmd, sizeof cmd, "click %d %d %d", g_down_fx, g_down_fy, sh);
                    write_cmd(cmd);
                }
            }
        }
        return TRUE;
    }
    return FALSE;
}

static gboolean live_motion(GdkEventMotion *e) {
    if (g_pie_on) {
        int vh = pie_var_hit_at((int)e->x, (int)e->y);
        int h = pie_pick_at((int)e->x, (int)e->y);
        if (h != g_pie_hit || vh != g_pie_vhit) {
            g_pie_hit = h;
            g_pie_vhit = vh;
            if (g_da) gtk_widget_queue_draw(g_da);
        }
        return TRUE;
    }
    int fx = (int)e->x - g_ox;
    int fy = (int)e->y - g_oy;
    int mode = 0, tool = 0, nclick = 0;
    read_tool_state(&mode, &tool, &nclick);
    if (g_mmb && (e->state & GDK_BUTTON2_MASK)) {
        int dx = fx - g_last_fx;
        int dy = fy - g_last_fy;
        if (dx || dy) {
            char cmd[64];
            snprintf(cmd, sizeof cmd, "pan %d %d", dx, dy);
            write_cmd(cmd);
            g_last_fx = fx;
            g_last_fy = fy;
        }
        return TRUE;
    }
    if (g_dragging && (e->state & GDK_BUTTON1_MASK)) {
        int dx = fx - g_last_fx;
        int dy = fy - g_last_fy;
        if (abs(fx - g_down_fx) >= 3 || abs(fy - g_down_fy) >= 3) g_moved = 1;
        if (mode == 1 && tool_is_select(tool)) {
            if (abs(fx - g_last_hx) >= 2 || abs(fy - g_last_hy) >= 2) {
                g_pend_hover = 1;
                g_hover_fx = fx;
                g_hover_fy = fy;
                g_last_hx = fx;
                g_last_hy = fy;
            }
        } else if (mode == 1 && (nclick > 0 || g_have_anchor)) {
            if (dx || dy) {
                g_pend_hover = 1;
                g_hover_fx = fx;
                g_hover_fy = fy;
                g_last_fx = fx;
                g_last_fy = fy;
            }
        } else if (mode == 0 && tool == 22 && nclick == 3 && (dx || dy)) {
            char cmd[80];
            snprintf(cmd, sizeof cmd, "rdrag %d %d %d %d", dx, dy, g_down_fx, g_down_fy);
            write_cmd(cmd);
            g_last_fx = fx;
            g_last_fy = fy;
            g_moved = 1;
        } else if (dx || dy) {
            char cmd[64];
            snprintf(cmd, sizeof cmd, "orbit %d %d", dx, dy);
            write_cmd(cmd);
            g_last_fx = fx;
            g_last_fy = fy;
        }
        return TRUE;
    }
    if (mode == 1 && tool_is_select(tool)) {
        if (abs(fx - g_last_hx) >= 2 || abs(fy - g_last_hy) >= 2) {
            g_pend_hover = 1;
            g_hover_fx = fx;
            g_hover_fy = fy;
            g_last_hx = fx;
            g_last_hy = fy;
        }
        return TRUE;
    }
    if (mode == 1 && (nclick > 0 || g_have_anchor)) {
        if (abs(fx - g_last_hx) >= 1 || abs(fy - g_last_hy) >= 1) {
            g_pend_hover = 1;
            g_hover_fx = fx;
            g_hover_fy = fy;
            g_last_hx = fx;
            g_last_hy = fy;
        }
        return TRUE;
    }
    if (mode == 0 && tool == 22 && nclick == 3) {
        if (abs(fx - g_last_hx) >= 2 || abs(fy - g_last_hy) >= 2) {
            char cmd[64];
            snprintf(cmd, sizeof cmd, "rhover %d %d", fx, fy);
            write_cmd(cmd);
            g_last_hx = fx;
            g_last_hy = fy;
        }
    }
    return FALSE;
}

static gboolean on_live_scroll(GtkWidget *, GdkEventScroll *e, gpointer) {
    if (!g_live) return FALSE;
    if (e->direction == GDK_SCROLL_UP || (e->direction == GDK_SCROLL_SMOOTH && e->delta_y < 0))
        write_cmd("zoom 1");
    else if (e->direction == GDK_SCROLL_DOWN || (e->direction == GDK_SCROLL_SMOOTH && e->delta_y > 0))
        write_cmd("zoom -1");
    return TRUE;
}

static void ang_note_src(const char *hud) {
    if (g_dim_kind != 2 || !hud) return;
    const char *p = strstr(hud, " ANG ");
    if (!p) return;
    if (strstr(p, " edge")) g_ang_src = 2;
    else if (strstr(p, " point")) g_ang_src = 3;
    else if (strstr(p, " axis")) g_ang_src = 1;
    else if (strstr(p, " letter")) g_ang_src = 0;
    else return;
    g_ang_hold = 0;
}

static gboolean live_key(GdkEventKey *ev) {
    guint kv = ev->keyval;
    guint st = ev->state & GDK_SHIFT_MASK;
    if (kv == GDK_KEY_F1) {
        on_help(NULL, NULL);
        return TRUE;
    }
    if ((ev->state & GDK_CONTROL_MASK) && (kv == GDK_KEY_s || kv == GDK_KEY_S)) {
        on_save(NULL, NULL);
        return TRUE;
    }
    if ((ev->state & GDK_CONTROL_MASK) && (kv == GDK_KEY_q || kv == GDK_KEY_Q)) {
        if (confirm_leave(NULL)) {
            write_cmd("quit");
            gtk_main_quit();
        }
        return TRUE;
    }
    if (kv == GDK_KEY_Escape) {
        if (g_card) hide_card();
        write_cmd("cancel");
        g_have_anchor = 0;
        pie_close();
        hud_clear_typein();
        if (g_da) gtk_widget_queue_draw(g_da);
        return TRUE;
    }
    if (hud_active()) {
        if (hud_is_enter(kv)) {
            hud_commit();
            return TRUE;
        }
        if (g_dim_kind == 2) {
            if (kv == GDK_KEY_ISO_Left_Tab || kv == GDK_KEY_Tab ||
                kv == GDK_KEY_Up || kv == GDK_KEY_KP_Up ||
                kv == GDK_KEY_Down || kv == GDK_KEY_KP_Down) {
                g_ang_field = g_ang_field ? 0 : 1;
                g_hud_idle = 0;
                if (g_da) gtk_widget_queue_draw(g_da);
                return TRUE;
            }
            if (g_ang_field == 0 &&
                (kv == GDK_KEY_Left || kv == GDK_KEY_KP_Left ||
                 kv == GDK_KEY_Right || kv == GDK_KEY_KP_Right)) {
                if (kv == GDK_KEY_Left || kv == GDK_KEY_KP_Left)
                    g_ang_axis = (g_ang_axis + 2) % 3;
                else
                    g_ang_axis = (g_ang_axis + 1) % 3;
                g_ang_src = 0;
                g_ang_hold = 0;
                g_hud_idle = 0;
                hud_ang_live();
                if (g_da) gtk_widget_queue_draw(g_da);
                return TRUE;
            }
            if (g_ang_field == 0 &&
                (kv == GDK_KEY_x || kv == GDK_KEY_X || kv == GDK_KEY_y || kv == GDK_KEY_Y ||
                 kv == GDK_KEY_z || kv == GDK_KEY_Z)) {
                if (kv == GDK_KEY_y || kv == GDK_KEY_Y) g_ang_axis = 1;
                else if (kv == GDK_KEY_z || kv == GDK_KEY_Z) g_ang_axis = 2;
                else g_ang_axis = 0;
                g_ang_src = 0;
                g_ang_hold = 0;
                g_hud_idle = 0;
                hud_ang_live();
                if (g_da) gtk_widget_queue_draw(g_da);
                return TRUE;
            }
        }
        if (g_dimhud[0]) {
            if (kv == GDK_KEY_ISO_Left_Tab || (kv == GDK_KEY_Tab && st)) {
                hud_nav("hstab");
                return TRUE;
            }
            if (kv == GDK_KEY_Tab || kv == GDK_KEY_Down || kv == GDK_KEY_KP_Down) {
                hud_nav("htab");
                return TRUE;
            }
            if (kv == GDK_KEY_Up || kv == GDK_KEY_KP_Up) {
                hud_nav("hstab");
                return TRUE;
            }
            if (kv == GDK_KEY_Left || kv == GDK_KEY_KP_Left) {
                hud_nav("hleft");
                return TRUE;
            }
            if (kv == GDK_KEY_Right || kv == GDK_KEY_KP_Right) {
                hud_nav("hright");
                return TRUE;
            }
        }
        if (kv == GDK_KEY_BackSpace || kv == GDK_KEY_Delete || kv == GDK_KEY_KP_Delete) {
            if (g_dim_sel || g_dimn <= 0) {
                g_dimn = 0;
                g_dimbuf[0] = 0;
                g_dim_sel = 0;
            } else {
                g_dimbuf[--g_dimn] = 0;
            }
            g_hud_idle = 0;
            hud_ang_live();
            if (g_da) gtk_widget_queue_draw(g_da);
            return TRUE;
        }
        int dig = hud_digit_char(kv);
        if (dig >= 0) {
            if (hud_only_enum()) {
                if (g_da) gtk_widget_queue_draw(g_da);
                return TRUE;
            }
            if (hud_active_is_enum()) write_cmd("htab");
            if (g_dim_sel) {
                g_dimn = 0;
                g_dimbuf[0] = 0;
                g_dim_sel = 0;
            }
            if (g_dim_kind == 2) g_ang_field = 1;
            if (g_dimn < 16) {
                g_dimbuf[g_dimn++] = (char)dig;
                g_dimbuf[g_dimn] = 0;
            }
            g_hud_idle = 0;
            hud_ang_live();
            if (g_da) gtk_widget_queue_draw(g_da);
            return TRUE;
        }
        if ((kv == GDK_KEY_period || kv == GDK_KEY_KP_Decimal) && g_dimn < 16) {
            if (g_dim_sel) {
                g_dimn = 0;
                g_dimbuf[0] = 0;
                g_dim_sel = 0;
            }
            if (g_dimn > 0 && !strchr(g_dimbuf, '.')) {
                g_dimbuf[g_dimn++] = '.';
                g_dimbuf[g_dimn] = 0;
                g_hud_idle = 0;
                hud_ang_live();
                if (g_da) gtk_widget_queue_draw(g_da);
            }
            return TRUE;
        }
        if ((kv == GDK_KEY_minus || kv == GDK_KEY_KP_Subtract) && (g_dimn == 0 || g_dim_sel)) {
            g_dimbuf[0] = '-';
            g_dimbuf[1] = 0;
            g_dimn = 1;
            g_dim_sel = 0;
            g_hud_idle = 0;
            hud_ang_live();
            if (g_da) gtk_widget_queue_draw(g_da);
            return TRUE;
        }
        if ((kv == GDK_KEY_n || kv == GDK_KEY_N || kv == GDK_KEY_s || kv == GDK_KEY_S) &&
            (g_dimn == 0 || g_dim_sel) && g_dim_kind == 0) {
            g_dimbuf[0] = (kv == GDK_KEY_s || kv == GDK_KEY_S) ? 's' : 'n';
            g_dimbuf[1] = 0;
            g_dimn = 1;
            g_dim_sel = 0;
            g_hud_idle = 0;
            if (g_da) gtk_widget_queue_draw(g_da);
            return TRUE;
        }
        return TRUE;
    }
    if (hud_is_enter(kv)) {
        write_cmd("skok");
        return TRUE;
    }
    if (kv == GDK_KEY_m || kv == GDK_KEY_M) {
        write_cmd("mode");
        return TRUE;
    }
    return FALSE;
}

static gboolean poll_tick(gpointer) {
    if (!g_live) return G_SOURCE_REMOVE;
    if (g_pend_hover) {
        char cmd[64];
        snprintf(cmd, sizeof cmd, "hover %d %d", g_hover_fx, g_hover_fy);
        write_cmd(cmd);
        g_pend_hover = 0;
    }
    int g = read_gen();
    if (g != g_last_gen && g >= 0) {
        if (load_frame() == 0) g_last_gen = g;
        if (g_da) gtk_widget_queue_draw(g_da);
    }
    char hud[512], st[512], dh[256];
    read_line_file(path_hud, hud, sizeof hud);
    read_line_file(path_status, st, sizeof st);
    read_line_file(path_dimhud, dh, sizeof dh);
    if (strcmp(dh, g_dimhud) != 0) {
        snprintf(g_dimhud, sizeof g_dimhud, "%s", dh);
        g_hud_idle = 0;
        if (dh[0] && g_dim_kind == 0) hud_seed_from_card();
        if (!dh[0] && g_dim_kind == 0) hud_clear_typein();
        if (g_da) gtk_widget_queue_draw(g_da);
    }
    if (hud_active()) {
        if (g_da && g_win && gtk_window_is_active(GTK_WINDOW(g_win)))
            gtk_widget_grab_focus(g_da);
        g_hud_idle++;
        if ((g_hud_idle % 28) == 0) {
            g_hud_blink = !g_hud_blink;
            if (g_da) gtk_widget_queue_draw(g_da);
        }
        if (g_hud_idle > 1250) {
            write_cmd("hudoff");
            hud_clear_typein();
            if (g_da) gtk_widget_queue_draw(g_da);
        }
    } else {
        g_hud_idle = 0;
    }
    if (strcmp(hud, g_hud_line) != 0) {
        snprintf(g_hud_line, sizeof g_hud_line, "%s", hud);
        if (g_hud_bar) gtk_label_set_text(GTK_LABEL(g_hud_bar), hud[0] ? hud : " ");
        ang_note_src(hud);
        if (g_da) gtk_widget_queue_draw(g_da);
    }
    if (strcmp(st, g_status_txt) != 0) snprintf(g_status_txt, sizeof g_status_txt, "%s", st);
    if (!g_doc_name[0] && strncmp(st, "DOC ", 4) == 0) {
        const char *p = st + 4;
        char raw[64];
        int i = 0;
        while (p[i] && p[i] != ' ' && p[i] != '\n' && i < 63) {
            raw[i] = p[i];
            i++;
        }
        raw[i] = 0;
        sanitize_doc_name(g_doc_name, sizeof g_doc_name, raw);
        if (strcmp(g_doc_name, "untitled") == 0) g_doc_name[0] = 0;
    }
    poll_notice();
    refresh_status();
    int mode = 0, tool = 0, nclick = 0;
    read_tool_state(&mode, &tool, &nclick);
    if (nclick == 0 && !g_dragging) g_have_anchor = 0;
    if (g_mode) gtk_label_set_text(GTK_LABEL(g_mode), mode == 1 ? "  SKETCH MODE  " : "  3D MODEL MODE  ");
    int hist_before = g_hc;
    int hn_before = g_hn;
    load_hist();
    load_tree();
    if (g_hc != hist_before || g_hn != hn_before) restyle_tree();
    return TRUE;
}

static void sanitize_doc_name(char *d, size_t dn, const char *s) {
    size_t o = 0;
    if (!s) s = "";
    for (; *s && o + 1 < dn; s++) {
        unsigned char c = (unsigned char)*s;
        int ok = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z')
              || (c >= 'a' && c <= 'z') || c == '_' || c == '-' || c == '.';
        if (ok) d[o++] = (char)c;
    }
    if (o == 0) {
        snprintf(d, dn, "untitled");
        return;
    }
    d[o] = 0;
}

static void wait_kernel_idle(void) {
    for (int i = 0; i < 400; i++) {
        FILE *cf = fopen(path_cmd, "r");
        int busy = 0;
        if (cf) {
            int c = fgetc(cf);
            if (c != EOF && c != '\n' && c != '\r' && c != ' ') busy = 1;
            fclose(cf);
        }
        if (!busy) return;
        usleep(5000);
    }
}

struct DocRow {
    char name[64];
    char kind[24];
};

static int fetch_doc_rows(DocRow *rows, int maxn) {
    int n = 0;
    write_cmd("files");
    wait_kernel_idle();
    usleep(25000);
    FILE *f = fopen(path_parts, "r");
    if (!f) return 0;
    char line[128];
    while (n < maxn && fgets(line, sizeof line, f)) {
        char *nl = strchr(line, '\n');
        if (nl) *nl = 0;
        if (!line[0] || line[0] == '(') continue;
        char *tab = strchr(line, '\t');
        if (tab) {
            *tab = 0;
            snprintf(rows[n].name, sizeof rows[n].name, "%.63s", line);
            snprintf(rows[n].kind, sizeof rows[n].kind, "%.23s", tab + 1);
        } else {
            snprintf(rows[n].name, sizeof rows[n].name, "%.63s", line);
            snprintf(rows[n].kind, sizeof rows[n].kind, "part");
        }
        if (rows[n].name[0]) n++;
    }
    fclose(f);
    return n;
}

enum { DOC_OPEN = 0, DOC_SAVE = 1, DOC_DELETE = 2 };

static int is_stash_name(const char *n) {
    size_t L = n ? strlen(n) : 0;
    return L >= 6 && strcmp(n + L - 6, "_dirty") == 0;
}

static int app_is_dirty(void) {
    int mode = 0, tool = 0, nclick = 0, dirty = 0;
    FILE *f = fopen(path_tool, "r");
    if (!f) return g_dirty;
    if (fscanf(f, "%d %d %d %d", &mode, &tool, &nclick, &dirty) >= 4)
        g_dirty = dirty ? 1 : 0;
    fclose(f);
    return g_dirty;
}

static const char *kind_token(int i) {
    switch (i) {
    case 1: return "assembly";
    case 2: return "group";
    case 3: return "machine";
    default: return "part";
    }
}

static void doc_fill_entry(GtkTreeView *tv, gpointer entp) {
    GtkEntry *ent = GTK_ENTRY(entp);
    GtkTreeSelection *sel = gtk_tree_view_get_selection(tv);
    GtkTreeModel *m = NULL;
    GtkTreeIter it;
    if (!gtk_tree_selection_get_selected(sel, &m, &it)) return;
    gchar *nm = NULL;
    gtk_tree_model_get(m, &it, 0, &nm, -1);
    if (nm) {
        gtk_entry_set_text(ent, nm);
        g_free(nm);
    }
}

static int doc_dialog(int mode) {
    const char *title = "Open document";
    const char *oklab = "Open";
    if (mode == DOC_SAVE) { title = "Save document"; oklab = "Save"; }
    if (mode == DOC_DELETE) { title = "Delete document"; oklab = "Delete"; }
    DocRow rows[50];
    int nr = fetch_doc_rows(rows, 50);
    GtkWidget *dlg = gtk_dialog_new_with_buttons(
        title, GTK_WINDOW(g_win), GTK_DIALOG_MODAL,
        "Cancel", GTK_RESPONSE_CANCEL, oklab, GTK_RESPONSE_ACCEPT, NULL);
    GtkWidget *box = gtk_dialog_get_content_area(GTK_DIALOG(dlg));
    gtk_widget_set_margin_start(box, 10);
    gtk_widget_set_margin_end(box, 10);
    gtk_widget_set_margin_top(box, 8);
    GtkWidget *hint = gtk_label_new(
        mode == DOC_SAVE
            ? "Pick an existing name to overwrite, or type a new one."
            : "Saved documents. Click a row, then confirm.");
    gtk_label_set_xalign(GTK_LABEL(hint), 0);
    gtk_box_pack_start(GTK_BOX(box), hint, FALSE, FALSE, 4);
    GtkListStore *store = gtk_list_store_new(2, G_TYPE_STRING, G_TYPE_STRING);
    for (int i = 0; i < nr; i++) {
        if (is_stash_name(rows[i].name)) continue;
        GtkTreeIter it;
        gtk_list_store_append(store, &it);
        gtk_list_store_set(store, &it, 0, rows[i].name, 1, rows[i].kind, -1);
    }
    GtkWidget *tv = gtk_tree_view_new_with_model(GTK_TREE_MODEL(store));
    g_object_unref(store);
    gtk_tree_view_set_headers_visible(GTK_TREE_VIEW(tv), TRUE);
    gtk_tree_view_append_column(GTK_TREE_VIEW(tv),
        gtk_tree_view_column_new_with_attributes("Name", gtk_cell_renderer_text_new(), "text", 0, NULL));
    gtk_tree_view_append_column(GTK_TREE_VIEW(tv),
        gtk_tree_view_column_new_with_attributes("Kind", gtk_cell_renderer_text_new(), "text", 1, NULL));
    GtkWidget *sc = gtk_scrolled_window_new(NULL, NULL);
    gtk_widget_set_size_request(sc, 420, 220);
    gtk_container_add(GTK_CONTAINER(sc), tv);
    gtk_box_pack_start(GTK_BOX(box), sc, TRUE, TRUE, 4);
    GtkWidget *ent = gtk_entry_new();
    gtk_entry_set_placeholder_text(GTK_ENTRY(ent), "letters numbers _ . -");
    gtk_entry_set_activates_default(GTK_ENTRY(ent), TRUE);
    if (mode == DOC_SAVE && g_doc_name[0]) gtk_entry_set_text(GTK_ENTRY(ent), g_doc_name);
    gtk_box_pack_start(GTK_BOX(box), ent, FALSE, FALSE, 4);
    GtkWidget *combo = NULL;
    if (mode == DOC_SAVE) {
        GtkWidget *row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
        gtk_box_pack_start(GTK_BOX(row), gtk_label_new("Save as"), FALSE, FALSE, 0);
        combo = gtk_combo_box_text_new();
        gtk_combo_box_text_append_text(GTK_COMBO_BOX_TEXT(combo), "Part");
        gtk_combo_box_text_append_text(GTK_COMBO_BOX_TEXT(combo), "Assembly");
        gtk_combo_box_text_append_text(GTK_COMBO_BOX_TEXT(combo), "Group");
        gtk_combo_box_text_append_text(GTK_COMBO_BOX_TEXT(combo), "Machine");
        gtk_combo_box_set_active(GTK_COMBO_BOX(combo), 0);
        gtk_box_pack_start(GTK_BOX(row), combo, TRUE, TRUE, 0);
        gtk_box_pack_start(GTK_BOX(box), row, FALSE, FALSE, 4);
    }
    g_signal_connect(tv, "cursor-changed", G_CALLBACK(doc_fill_entry), ent);
    gtk_dialog_set_default_response(GTK_DIALOG(dlg), GTK_RESPONSE_ACCEPT);
    gtk_widget_show_all(dlg);
    int did = 0;
    if (gtk_dialog_run(GTK_DIALOG(dlg)) == GTK_RESPONSE_ACCEPT) {
        char tbuf[64];
        sanitize_doc_name(tbuf, sizeof tbuf, gtk_entry_get_text(GTK_ENTRY(ent)));
        if (tbuf[0]) {
            if (mode == DOC_DELETE) {
                GtkWidget *ask = gtk_message_dialog_new(
                    GTK_WINDOW(g_win), GTK_DIALOG_MODAL, GTK_MESSAGE_WARNING, GTK_BUTTONS_OK_CANCEL,
                    "Delete '%s' from Postgres? This cannot be undone.", tbuf);
                if (gtk_dialog_run(GTK_DIALOG(ask)) == GTK_RESPONSE_OK) {
                    char cmd[96];
                    snprintf(cmd, sizeof cmd, "forget %.48s", tbuf);
                    write_cmd(cmd);
                    did = 1;
                }
                gtk_widget_destroy(ask);
            } else if (mode == DOC_SAVE) {
                int exists = 0;
                for (int i = 0; i < nr; i++) {
                    if (!is_stash_name(rows[i].name) && strcmp(rows[i].name, tbuf) == 0) exists = 1;
                }
                int do_save = 1, overwrite = 0;
                if (exists) {
                    GtkWidget *ask = gtk_message_dialog_new(
                        GTK_WINDOW(g_win), GTK_DIALOG_MODAL, GTK_MESSAGE_QUESTION, GTK_BUTTONS_NONE,
                        "'%s' already exists.\n\nOverwrite replaces it. Keep leaves it unchanged.", tbuf);
                    gtk_dialog_add_button(GTK_DIALOG(ask), "Keep", GTK_RESPONSE_REJECT);
                    gtk_dialog_add_button(GTK_DIALOG(ask), "Overwrite", GTK_RESPONSE_ACCEPT);
                    gtk_dialog_add_button(GTK_DIALOG(ask), "Cancel", GTK_RESPONSE_CANCEL);
                    int ar = gtk_dialog_run(GTK_DIALOG(ask));
                    gtk_widget_destroy(ask);
                    if (ar == GTK_RESPONSE_ACCEPT) overwrite = 1;
                    else do_save = 0;
                }
                if (do_save) {
                    int ki = combo ? gtk_combo_box_get_active(GTK_COMBO_BOX(combo)) : 0;
                    char cmd[96];
                    snprintf(cmd, sizeof cmd, "setkind %s", kind_token(ki));
                    write_cmd(cmd);
                    snprintf(cmd, sizeof cmd, "name %.48s", tbuf);
                    write_cmd(cmd);
                    snprintf(g_doc_name, sizeof g_doc_name, "%s", tbuf);
                    write_cmd(overwrite ? "saveover" : "save");
                    did = 1;
                }
            } else {
                char stashn[72];
                snprintf(stashn, sizeof stashn, "%.56s_dirty", tbuf);
                int has_stash = 0;
                for (int i = 0; i < nr; i++) if (strcmp(rows[i].name, stashn) == 0) has_stash = 1;
                char cmd[96];
                if (has_stash) {
                    GtkWidget *ask = gtk_message_dialog_new(
                        GTK_WINDOW(g_win), GTK_DIALOG_MODAL, GTK_MESSAGE_QUESTION, GTK_BUTTONS_NONE,
                        "'%s' has stashed unsaved changes.\n\nAccept loads them. Discard opens the last save.", tbuf);
                    gtk_dialog_add_button(GTK_DIALOG(ask), "Accept", GTK_RESPONSE_ACCEPT);
                    gtk_dialog_add_button(GTK_DIALOG(ask), "Discard", GTK_RESPONSE_NO);
                    gtk_dialog_add_button(GTK_DIALOG(ask), "Cancel", GTK_RESPONSE_CANCEL);
                    int ar = gtk_dialog_run(GTK_DIALOG(ask));
                    gtk_widget_destroy(ask);
                    if (ar == GTK_RESPONSE_CANCEL || ar == GTK_RESPONSE_DELETE_EVENT) {
                        gtk_widget_destroy(dlg);
                        return 0;
                    }
                    if (ar == GTK_RESPONSE_ACCEPT) {
                        snprintf(cmd, sizeof cmd, "name %.48s", stashn);
                        write_cmd(cmd);
                        write_cmd("load");
                        snprintf(cmd, sizeof cmd, "name %.48s", tbuf);
                        write_cmd(cmd);
                    } else {
                        snprintf(cmd, sizeof cmd, "forget %.48s", stashn);
                        write_cmd(cmd);
                        snprintf(cmd, sizeof cmd, "name %.48s", tbuf);
                        write_cmd(cmd);
                        write_cmd("load");
                    }
                } else {
                    snprintf(cmd, sizeof cmd, "name %.48s", tbuf);
                    write_cmd(cmd);
                    write_cmd("load");
                }
                snprintf(g_doc_name, sizeof g_doc_name, "%s", tbuf);
                did = 1;
            }
        }
    }
    gtk_widget_destroy(dlg);
    return did;
}

static int confirm_leave(const char *then_cmd) {
    if (!g_live) return 1;
    if (!app_is_dirty()) {
        if (then_cmd && then_cmd[0]) write_cmd(then_cmd);
        return 1;
    }
    const char *who = g_doc_name[0] ? g_doc_name : "untitled";
    GtkWidget *ask = gtk_message_dialog_new(
        GTK_WINDOW(g_win), GTK_DIALOG_MODAL, GTK_MESSAGE_WARNING, GTK_BUTTONS_NONE,
        "'%s' has unsaved changes.\n\nSave writes the part. Stash keeps a dirty copy. Discard throws the changes away.",
        who);
    gtk_dialog_add_button(GTK_DIALOG(ask), "Save…", GTK_RESPONSE_YES);
    gtk_dialog_add_button(GTK_DIALOG(ask), "Stash", GTK_RESPONSE_APPLY);
    gtk_dialog_add_button(GTK_DIALOG(ask), "Discard", GTK_RESPONSE_NO);
    gtk_dialog_add_button(GTK_DIALOG(ask), "Cancel", GTK_RESPONSE_CANCEL);
    int r = gtk_dialog_run(GTK_DIALOG(ask));
    gtk_widget_destroy(ask);
    if (r == GTK_RESPONSE_CANCEL || r == GTK_RESPONSE_DELETE_EVENT) return 0;
    if (r == GTK_RESPONSE_YES) {
        if (!doc_dialog(DOC_SAVE)) return 0;
        wait_kernel_idle();
    } else if (r == GTK_RESPONSE_APPLY) {
        write_cmd("stash");
        wait_kernel_idle();
    }
    if (then_cmd && then_cmd[0]) write_cmd(then_cmd);
    return 1;
}

static void on_newdoc(GtkWidget *, gpointer) { confirm_leave("newdoc"); }
static void on_close_doc(GtkWidget *, gpointer) { confirm_leave("close"); }
static void on_save(GtkWidget *, gpointer) {
    if (g_doc_name[0]) {
        char cmd[96];
        snprintf(cmd, sizeof cmd, "name %.48s", g_doc_name);
        write_cmd(cmd);
        write_cmd("saveover");
        return;
    }
    doc_dialog(DOC_SAVE);
}
static void on_save_as(GtkWidget *, gpointer) { doc_dialog(DOC_SAVE); }
static void on_load(GtkWidget *, gpointer) {
    if (!confirm_leave(NULL)) return;
    doc_dialog(DOC_OPEN);
}
static void on_delete_part(GtkWidget *, gpointer) { doc_dialog(DOC_DELETE); }

static void prompt_cmd_name(const char *title, const char *prefix, const char *seed) {
    GtkWidget *dlg = gtk_dialog_new_with_buttons(
        title, GTK_WINDOW(g_win), GTK_DIALOG_MODAL,
        "Cancel", GTK_RESPONSE_CANCEL, "OK", GTK_RESPONSE_ACCEPT, NULL);
    GtkWidget *ent = gtk_entry_new();
    gtk_entry_set_text(GTK_ENTRY(ent), seed && seed[0] ? seed : "");
    gtk_entry_set_activates_default(GTK_ENTRY(ent), TRUE);
    gtk_container_add(GTK_CONTAINER(gtk_dialog_get_content_area(GTK_DIALOG(dlg))), ent);
    gtk_widget_set_margin_start(ent, 8);
    gtk_widget_set_margin_end(ent, 8);
    gtk_widget_set_margin_top(ent, 8);
    gtk_widget_show_all(dlg);
    gtk_dialog_set_default_response(GTK_DIALOG(dlg), GTK_RESPONSE_ACCEPT);
    if (gtk_dialog_run(GTK_DIALOG(dlg)) == GTK_RESPONSE_ACCEPT) {
        char tbuf[64];
        sanitize_doc_name(tbuf, sizeof tbuf, gtk_entry_get_text(GTK_ENTRY(ent)));
        if (tbuf[0]) {
            char cmd[96];
            snprintf(cmd, sizeof cmd, "%s %.48s", prefix, tbuf);
            write_cmd(cmd);
        }
    }
    gtk_widget_destroy(dlg);
}

static void on_name_part(GtkWidget *, gpointer) {
    prompt_cmd_name("Part name", "name", g_doc_name[0] ? g_doc_name : "untitled");
}

static void on_import(GtkWidget *, gpointer) {
    GtkWidget *dlg = gtk_file_chooser_dialog_new(
        "Import DXF", GTK_WINDOW(g_win), GTK_FILE_CHOOSER_ACTION_OPEN,
        "Cancel", GTK_RESPONSE_CANCEL, "Open", GTK_RESPONSE_ACCEPT, NULL);
    GtkFileFilter *ff = gtk_file_filter_new();
    gtk_file_filter_set_name(ff, "DXF");
    gtk_file_filter_add_pattern(ff, "*.dxf");
    gtk_file_chooser_add_filter(GTK_FILE_CHOOSER(dlg), ff);
    if (gtk_dialog_run(GTK_DIALOG(dlg)) == GTK_RESPONSE_ACCEPT) {
        char *fn = gtk_file_chooser_get_filename(GTK_FILE_CHOOSER(dlg));
        if (fn) {
            FILE *f = fopen(path_path, "w");
            if (f) {
                fputs(fn, f);
                fputc('\n', f);
                fclose(f);
                write_cmd("import");
            }
            g_free(fn);
        }
    }
    gtk_widget_destroy(dlg);
}

static void on_help(GtkButton *, gpointer) {
    GtkWidget *dlg = gtk_dialog_new_with_buttons(
        "How to use AILang CAD   (F1)", GTK_WINDOW(g_win),
        GTK_DIALOG_MODAL, "Close", GTK_RESPONSE_CLOSE, NULL);
    gtk_window_set_default_size(GTK_WINDOW(dlg), 640, 520);
    GtkWidget *scr = gtk_scrolled_window_new(NULL, NULL);
    gtk_widget_set_vexpand(scr, TRUE);
    GtkWidget *tv = gtk_text_view_new();
    gtk_text_view_set_wrap_mode(GTK_TEXT_VIEW(tv), GTK_WRAP_WORD);
    gtk_text_view_set_editable(GTK_TEXT_VIEW(tv), FALSE);
    gtk_text_view_set_left_margin(GTK_TEXT_VIEW(tv), 12);
    gtk_text_view_set_right_margin(GTK_TEXT_VIEW(tv), 12);
    GtkTextBuffer *tb = gtk_text_view_get_buffer(GTK_TEXT_VIEW(tv));
    const char *paths[] = {
        "docs/cad/CAD_UI_MANUAL.md",
        "/home/bob/Ailang-Self-Hosting-/docs/cad/CAD_UI_MANUAL.md",
        NULL
    };
    int loaded = 0;
    for (int i = 0; paths[i]; i++) {
        gchar *txt = NULL;
        if (g_file_get_contents(paths[i], &txt, NULL, NULL) && txt) {
            gtk_text_buffer_set_text(tb, txt, -1);
            g_free(txt);
            loaded = 1;
            break;
        }
    }
    if (!loaded) {
        gtk_text_buffer_set_text(tb,
            "Yellow card: the bright row is the field you type.\n"
            "Click a row to select it. Tab / Down moves on. Left / Right changes a pick or an axis.\n"
            "Enter applies. Esc cancels.\n"
            "View: Grid, Planes, Sketch, Wire, Hide, and the solid slider.\n"
            "Right-click the view for the tool pie.\n", -1);
    }
    gtk_container_add(GTK_CONTAINER(scr), tv);
    gtk_box_pack_start(GTK_BOX(gtk_dialog_get_content_area(GTK_DIALOG(dlg))), scr, TRUE, TRUE, 6);
    gtk_widget_show_all(dlg);
    gtk_dialog_run(GTK_DIALOG(dlg));
    gtk_widget_destroy(dlg);
}

static gboolean recover_stashes(gpointer) {
    if (!g_live || !g_win) return G_SOURCE_REMOVE;
    DocRow rows[50];
    int nr = fetch_doc_rows(rows, 50);
    for (int i = 0; i < nr; i++) {
        if (!is_stash_name(rows[i].name)) continue;
        char base[64];
        snprintf(base, sizeof base, "%.63s", rows[i].name);
        size_t L = strlen(base);
        if (L >= 6) base[L - 6] = 0;
        if (!base[0]) snprintf(base, sizeof base, "untitled");
        GtkWidget *ask = gtk_message_dialog_new(
            GTK_WINDOW(g_win), GTK_DIALOG_MODAL, GTK_MESSAGE_QUESTION, GTK_BUTTONS_NONE,
            "Stashed unsaved work for '%s' was found.\n\nAccept loads those changes. Discard throws the stash away.",
            base);
        gtk_dialog_add_button(GTK_DIALOG(ask), "Accept", GTK_RESPONSE_ACCEPT);
        gtk_dialog_add_button(GTK_DIALOG(ask), "Discard", GTK_RESPONSE_NO);
        gtk_dialog_add_button(GTK_DIALOG(ask), "Later", GTK_RESPONSE_CANCEL);
        int ar = gtk_dialog_run(GTK_DIALOG(ask));
        gtk_widget_destroy(ask);
        if (ar == GTK_RESPONSE_CANCEL || ar == GTK_RESPONSE_DELETE_EVENT) continue;
        char cmd[96];
        if (ar == GTK_RESPONSE_ACCEPT) {
            snprintf(cmd, sizeof cmd, "name %.48s", rows[i].name);
            write_cmd(cmd);
            write_cmd("load");
            snprintf(cmd, sizeof cmd, "name %.48s", base);
            write_cmd(cmd);
            snprintf(g_doc_name, sizeof g_doc_name, "%s", base);
        } else {
            snprintf(cmd, sizeof cmd, "forget %.48s", rows[i].name);
            write_cmd(cmd);
        }
    }
    return G_SOURCE_REMOVE;
}

static void on_opac(GtkRange *r, gpointer) {
    char cmd[32];
    snprintf(cmd, sizeof cmd, "opac %d", (int)(gtk_range_get_value(r) + 0.5));
    write_cmd(cmd);
}

static void on_tree_fold(GtkButton *, gpointer) {
    if (g_tree_open_all) {
        g_nfold = 0;
        for (int i = 0; i < g_tn; i++) {
            if (!g_trow[i].has_child || g_nfold >= 96) continue;
            fold_key(&g_trow[i], g_fold_key[g_nfold], sizeof g_fold_key[0]);
            g_nfold++;
        }
        g_tree_open_all = 0;
        if (g_fold_btn) gtk_button_set_label(GTK_BUTTON(g_fold_btn), "Expand");
    } else {
        g_nfold = 0;
        g_tree_open_all = 1;
        if (g_fold_btn) gtk_button_set_label(GTK_BUTTON(g_fold_btn), "Collapse");
    }
    queue_tree_rebuild();
}

static gboolean on_delete_live(GtkWidget *, GdkEvent *, gpointer) {
    if (!confirm_leave(NULL)) return TRUE;
    if (g_live) write_cmd("quit");
    return FALSE;
}

static void on_quit_live(GtkWidget *, gpointer) {
    if (!confirm_leave(NULL)) return;
    if (g_live) write_cmd("quit");
    gtk_main_quit();
}

static void apply_css(void) {
    const char *css =
        "window, box, notebook { background-color:#14171e; background-image:none; color:#c5cbd8; }"
        "scrolledwindow, viewport { background-color:#161a22; background-image:none; color:#e8eef8; }"
        "#chipscroll, #chipscroll viewport { background-color:#0e1218; }"
        "button { background-color:#2a3142; background-image:none; color:#e1ebfa; border:1px solid #1a1f2a;"
        "  padding:4px 8px; min-height:28px; }"
        "button:hover { background-color:#3a4560; }"
        "#tool-btn { min-height:36px; min-width:40px; padding:2px 8px; }"
        "#tool-btn.on { border-color:#00c4c6; box-shadow: inset 0 0 0 1px #00c4c6; }"
        "notebook tab { padding:6px 12px; background-color:#1c202a; color:#9aa4b8; }"
        "notebook tab:checked { background-color:#2a3142; color:#00c4c6; }"
        "label { color:#c5cbd8; }"
        "menubar { background-color:#0e1218; background-image:none; color:#e8eef8; }"
        "menubar > menuitem { color:#e8eef8; padding:4px 12px; }"
        "menubar label { color:#e8eef8; }"
        "menubar > menuitem:hover { background-color:#1a5c5e; }"
        "menu { background-color:#e8ecf4; background-image:none; color:#1a2030;"
        "  border:1px solid #8a93a8; }"
        "menuitem { background-color:#e8ecf4; background-image:none; color:#1a2030;"
        "  padding:6px 14px; }"
        "menuitem label { color:#1a2030; }"
        "menuitem:hover { background-color:#00c4c6; color:#061014; }"
        "menuitem:hover label { color:#061014; }"
        "menuitem:disabled label { color:#6a7388; }"
        "dialog { background-color:#e8ecf4; color:#1a2030; }"
        "treeview { background-color:#ffffff; color:#1a2030; }"
        "treeview:selected { background-color:#1a5c5e; color:#ffffff; }"
        "textview, textview text { background-color:#ffffff; color:#1a2030; }"
        "scale { color:#c5cbd8; }"
        "scale trough { background-color:#2a3142; min-height:6px; }"
        "scale highlight { background-color:#00c4c6; }"
        "#foldbar { padding:2px 8px; min-height:22px; }"
        "dialog label { color:#1a2030; }"
        "entry { background-color:#ffffff; color:#1a2030; border:1px solid #8a93a8;"
        "  padding:4px 8px; }"
        "#modepill { background:#12383a; color:#00c4c6; padding:4px 10px; font-weight:bold; }"
        "#readout { color:#d8e4f4; font-family:monospace; font-size:12px; }"
        "#statbar { background:#10141b; color:#9aa4b8; padding:4px 8px; }"
        "#tldock { background:#0e1218; padding:4px 8px; }"
        "#tlchip { background:#2a3142; color:#c5cbd8; padding:2px 4px; min-height:36px; }"
        "#tlchip label { color:#8b93a3; font-size:10px; }"
        "#tlnow { background:#1a5c5e; color:#ffffff; padding:2px 4px; min-height:36px;"
        "  border-color:#00c4c6; }"
        "#tlnow label { color:#ffffff; font-size:10px; }"
        "#navhdr { background:#12161e; color:#8fdfe0; padding:6px 8px; font-weight:bold; }"
        "#thead { color:#8fdfe0; padding:3px 0; font-family:monospace; font-size:12px; }"
        "button.trow { background-color:#161a22; background-image:none;"
        "  border:1px solid transparent; min-height:22px;"
        "  padding:1px 6px; font-family:monospace; }"
        "button.trow label { color:#e8eef8; font-family:monospace; font-size:12px; }"
        "button.trow:hover { background-color:#1a2030; background-image:none; border-color:#3a4560; }"
        "button.trow.here { border-left:3px solid #00c4c6; }"
        "button.trow.sel { background-color:#143234; background-image:none; border-color:#00c4c6; }"
        "button.trow.sel label { color:#ffffff; }"
        "#errcard { background-color:#241418; background-image:none;"
        "  border:1px solid #5c2c30; border-left:3px solid #E8574A;"
        "  border-radius:4px; padding:6px 8px; }"
        "#errcard.pulse { border-color:#ffb4a8; }"
        "#errcard label { color:#f3ddd9; }"
        "#errcard.ok { background-color:#10241a; border:1px solid #1e5c3a;"
        "  border-left:3px solid #3dbe6e; }"
        "#errcard.ok label { color:#d7f3e3; }"
        "#errcard.ok.pulse { border-color:#b6f0cc; }"
        "#cardx { min-height:22px; min-width:22px; padding:0 6px; background:transparent;"
        "  border:none; color:#c9a8a4; }"
        "tooltip { background-color:#0c1016; border:1px solid #1a5c5e; }"
        "tooltip label { color:#e8eef8; }"
        "#topbar { background:#0e1218; }";
    GtkCssProvider *p = gtk_css_provider_new();
    GError *err = NULL;
    gtk_css_provider_load_from_data(p, css, -1, &err);
    if (err) {
        fprintf(stderr, "cad_shell: css: %s\n", err->message);
        g_error_free(err);
    }
    gtk_style_context_add_provider_for_screen(
        gdk_screen_get_default(), GTK_STYLE_PROVIDER(p),
        GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
    g_object_unref(p);
}

int main(int argc, char **argv) {
    gtk_init(&argc, &argv);
    g_live = 1;
    const char *icon = NULL;
    const char *dir = NULL;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--icons") == 0 && i + 1 < argc) {
            icon = argv[++i];
        } else if (!dir) {
            dir = argv[i];
        }
    }
    if (dir && dir[0]) snprintf(g_state, sizeof g_state, "%s", dir);
    if (g_state[0] && strcmp(g_state, "/tmp/cad_app") != 0) {
        fprintf(stderr, "cad_shell: the kernel writes /tmp/cad_app. Using that.\n");
    }
    snprintf(g_state, sizeof g_state, "/tmp/cad_app");
    paths_init();
    if (!find_icons(icon)) {
        fprintf(stderr, "cad_shell: no icon dir (CAD/host/icons, or set CAD_ICON_DIR)\n");
    }
    g_object_set(gtk_settings_get_default(), "gtk-tooltip-timeout", 500, NULL);
    apply_css();

    GtkWidget *win = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    g_win = win;
    gtk_window_set_title(GTK_WINDOW(win), "AILang CAD");
    gtk_window_set_default_size(GTK_WINDOW(win), 1180, 760);
    g_signal_connect(win, "delete-event", G_CALLBACK(on_delete_live), NULL);
    g_signal_connect(win, "destroy", G_CALLBACK(gtk_main_quit), NULL);
    g_signal_connect(win, "key-press-event", G_CALLBACK(on_key), NULL);

    GtkWidget *root = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    gtk_container_add(GTK_CONTAINER(win), root);

    GtkWidget *top = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_widget_set_name(top, "topbar");
    GtkWidget *file = gtk_menu_item_new_with_label("File");
    GtkWidget *fm = gtk_menu_new();
    if (g_live) {
        struct Item { const char *lab; GCallback cb; int sep; };
        Item items[] = {
            {"New", G_CALLBACK(on_newdoc), 0},
            {"Open…", G_CALLBACK(on_load), 0},
            {"Save", G_CALLBACK(on_save), 0},
            {"Save As…", G_CALLBACK(on_save_as), 0},
            {"Close", G_CALLBACK(on_close_doc), 0},
            {"Delete…", G_CALLBACK(on_delete_part), 0},
            {"-", NULL, 1},
            {"Name Part…", G_CALLBACK(on_name_part), 0},
            {"-", NULL, 1},
            {"Quit", G_CALLBACK(on_quit_live), 0},
        };
        for (unsigned i = 0; i < sizeof items / sizeof items[0]; i++) {
            if (items[i].sep) {
                gtk_menu_shell_append(GTK_MENU_SHELL(fm), gtk_separator_menu_item_new());
                continue;
            }
            GtkWidget *it = gtk_menu_item_new_with_label(items[i].lab);
            g_signal_connect(it, "activate", items[i].cb, NULL);
            gtk_menu_shell_append(GTK_MENU_SHELL(fm), it);
        }
    } else {
        GtkWidget *quit = gtk_menu_item_new_with_label("Quit");
        g_signal_connect(quit, "activate", G_CALLBACK(on_quit_live), NULL);
        gtk_menu_shell_append(GTK_MENU_SHELL(fm), quit);
    }
    gtk_menu_item_set_submenu(GTK_MENU_ITEM(file), fm);
    GtkWidget *mbar = gtk_menu_bar_new();
    gtk_menu_shell_append(GTK_MENU_SHELL(mbar), file);
    if (g_live) {
        GtkWidget *xfer = gtk_menu_item_new_with_label("Import / Export");
        GtkWidget *xm = gtk_menu_new();
        GtkWidget *it = gtk_menu_item_new_with_label("Import DXF…");
        g_signal_connect(it, "activate", G_CALLBACK(on_import), NULL);
        gtk_menu_shell_append(GTK_MENU_SHELL(xm), it);
        gtk_menu_shell_append(GTK_MENU_SHELL(xm), gtk_separator_menu_item_new());
        it = gtk_menu_item_new_with_label("Export STEP");
        g_signal_connect(it, "activate", G_CALLBACK(+[](GtkWidget *, gpointer) { write_cmd("step"); }), NULL);
        gtk_menu_shell_append(GTK_MENU_SHELL(xm), it);
        it = gtk_menu_item_new_with_label("Export DXF");
        g_signal_connect(it, "activate", G_CALLBACK(+[](GtkWidget *, gpointer) { write_cmd("dxf"); }), NULL);
        gtk_menu_shell_append(GTK_MENU_SHELL(xm), it);
        gtk_menu_item_set_submenu(GTK_MENU_ITEM(xfer), xm);
        gtk_menu_shell_append(GTK_MENU_SHELL(mbar), xfer);
    }
    gtk_box_pack_start(GTK_BOX(top), mbar, TRUE, TRUE, 0);
    GtkWidget *guest = gtk_label_new("Guest");
    gtk_widget_set_margin_end(guest, 10);
    gtk_box_pack_end(GTK_BOX(top), guest, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(root), top, FALSE, FALSE, 0);

    GtkWidget *hdr = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_widget_set_margin_start(hdr, 8);
    gtk_widget_set_margin_top(hdr, 4);
    gtk_widget_set_margin_bottom(hdr, 4);
    g_mode = gtk_label_new("  SKETCH MODE  ");
    gtk_widget_set_name(g_mode, "modepill");
    gtk_box_pack_start(GTK_BOX(hdr), g_mode, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(hdr), gtk_label_new("AILang CAD"), FALSE, FALSE, 4);
    {
        GtkWidget *hb = gtk_button_new_with_label("Help");
        gtk_widget_set_name(hb, "tool-btn");
        gtk_widget_set_tooltip_text(hb, "How to use the UI  (F1)");
        g_signal_connect(hb, "clicked", G_CALLBACK(on_help), NULL);
        gtk_box_pack_start(GTK_BOX(hdr), hb, FALSE, FALSE, 0);
    }
    if (g_live) {
        g_hud_bar = gtk_label_new(" ");
        gtk_label_set_xalign(GTK_LABEL(g_hud_bar), 1.0);
        gtk_label_set_ellipsize(GTK_LABEL(g_hud_bar), PANGO_ELLIPSIZE_START);
        gtk_box_pack_end(GTK_BOX(hdr), g_hud_bar, TRUE, TRUE, 8);
    }
    gtk_box_pack_start(GTK_BOX(root), hdr, FALSE, FALSE, 0);

    GtkWidget *nb = gtk_notebook_new();
    g_signal_connect(nb, "switch-page", G_CALLBACK(on_page), NULL);

    GtkWidget *sk = tab_box();
    gtk_box_pack_start(GTK_BOX(sk), tool_btn("sketch", "Sketch\nStart a sketch on the current plane.", 10, 0, 0, "sketch"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(sk), tool_btn("line", "Line\nDraw a line. Active when this window opens.", ID_LINE, 0, 0, "tool_line"), FALSE, FALSE, 0);
    {
        static const char *items[] = {"2-Point Rect", "Center Rect", "3-Point Rect", NULL};
        static const char *cmds[] = {"tool_rect", "tool_rectc", "tool_rect3", NULL};
        gtk_box_pack_start(GTK_BOX(sk), split_btn("rectangle", "Rect\nRectangle. The menu is the variants.", 11, 0, items, NULL, cmds), FALSE, FALSE, 0);
    }
    {
        static const char *items[] = {"Center Radius", "2-Point Circle", "3-Point Circle", NULL};
        static const char *cmds[] = {"tool_circ", "tool_circ2", "tool_circ3", NULL};
        gtk_box_pack_start(GTK_BOX(sk), split_btn("circle", "Circle\nCircle.", 12, 0, items, NULL, cmds), FALSE, FALSE, 0);
    }
    {
        static const char *items[] = {"3-Point Arc", "2-Point Arc", "Center Arc", NULL};
        static const char *cmds[] = {"tool_arc3", "tool_arc2", "tool_arc", NULL};
        gtk_box_pack_start(GTK_BOX(sk), split_btn("arc", "Arc\nArc.", 13, 0, items, NULL, cmds), FALSE, FALSE, 0);
    }
    {
        static const char *items[] = {
            "Center", "2-Point", "3-Point",
            "Triangle", "Square", "Pentagon", "Hexagon", "Octagon", NULL
        };
        static const char *cmds[] = {
            "pmode 0", "pmode 1", "pmode 2",
            "tool_poly3", "tool_poly4", "tool_poly5", "tool_poly6", "tool_poly8", NULL
        };
        gtk_box_pack_start(GTK_BOX(sk), split_btn("polygon", "Polygon\nRegular polygon.", 14, 0, items, NULL, cmds), FALSE, FALSE, 0);
    }
    {
        static const char *items[] = {"Control Points", "Finish Spline", NULL};
        static const char *cmds[] = {"tool_spline", "done", NULL};
        gtk_box_pack_start(GTK_BOX(sk), split_btn("spline", "Spline\nControl-point spline.", 15, 0, items, NULL, cmds), FALSE, FALSE, 0);
    }
    gtk_box_pack_start(GTK_BOX(sk), tool_btn("trim", "Trim\nCut a curve back to the next hit.", 16, 0, 0, "tool_trim"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(sk), tool_btn("fillet2d", "Fillet 2D\nRound a corner where two sketch curves meet.", ID_FILLET2, 2, 0, "tool_fillet2d"), FALSE, FALSE, 0);
    {
        static const char *items[] = {
            "#Absolute  (origin / axes)",
            "Point", "Fix to O", "Fix X", "Fix Y", "Dist to O",
            "Horiz", "Vert", "Radius",
            "-",
            "#Relative  (other geometry)",
            "Coincident", "On Line", "Tangent", "Equal R", "Distance", "Solve",
            NULL
        };
        static const char *cmds[] = {
            NULL,
            "tool_point", "cstr_fixo", "cstr_fixx", "cstr_fixy", "cstr_disto",
            "cstr_h", "cstr_v", "cstr_rad",
            NULL,
            NULL,
            "cstr_coinc", "cstr_pon", "cstr_tang", "cstr_eqr", "cstr_dist", "solve",
            NULL
        };
        gtk_box_pack_start(GTK_BOX(sk), split_btn("constraint", "Constrain\nSketch constraints.", 17, 0, items, NULL, cmds), FALSE, FALSE, 0);
    }
    gtk_box_pack_start(GTK_BOX(sk), tool_btn("project", "Project\nProject an edge into the sketch.", 18, 0, 0, "proj"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(sk), tool_btn("Move", "Move\nDrag sketch geometry. No 2D icon yet.", 19, 0, 1, "tool_move"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(sk), tool_btn("Clear Sketch", "Clear Sketch\nDelete the curves in this sketch.", 20, 0, 1, "csk"), FALSE, FALSE, 0);
    add_tab(nb, "Sketch", sk);

    GtkWidget *so = tab_box();
    gtk_box_pack_start(GTK_BOX(so), tool_btn("Pick", "Pick\nSelect a face or an edge.", 21, 0, 1, "tool_pick"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(so), tool_btn("sketch_on_face", "On Face\nSketch on the face under the cursor.", 22, 0, 0, "plane_top"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(so), tool_btn("extrude", "Extrude\nPad the profile.", 23, 0, 0, "repad"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(so), tool_btn("sweep", "Sweep\nSweep a profile along a path.", 24, 0, 0, "sweep"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(so), tool_btn("loft", "Loft\nLoft between profiles.", 25, 0, 0, "loft"), FALSE, FALSE, 0);
    {
        static const char *items[] = {"Line", "Arc", "Spline", NULL};
        static const char *cmds[] = {"rail", "rail a", "rail s", NULL};
        gtk_box_pack_start(GTK_BOX(so), split_btn("rail", "Rail\nGuide curve for a loft.", 26, 0, items, NULL, cmds), FALSE, FALSE, 0);
    }
    gtk_box_pack_start(GTK_BOX(so), tool_btn("revolve", "Revolve\nRevolve a profile around an axis.", 27, 0, 0, "revolve"), FALSE, FALSE, 0);
    {
        static const char *items[] = {"Fillet", "Chamfer", NULL};
        static const int cards[] = {3, 0};
        static const char *cmds[] = {"tool_fillet3d", "tool_chamfer", NULL};
        gtk_box_pack_start(GTK_BOX(so), split_btn("fillet", "Modify\nFillet or chamfer.", ID_FILLET3, 0, items, cards, cmds), FALSE, FALSE, 0);
    }
    add_tab(nb, "Solid", so);

    GtkWidget *cn = tab_box();
    {
        static const char *items[] = {"XY", "XZ", "YZ", NULL};
        static const char *cmds[] = {"plane_xy", "plane_xz", "plane_yz", NULL};
        gtk_box_pack_start(GTK_BOX(cn), split_btn("Datum", "Datum\nOrigin planes.", 28, 1, items, NULL, cmds), FALSE, FALSE, 0);
    }
    gtk_box_pack_start(GTK_BOX(cn), tool_btn("Pick Plane", "Pick Plane\nClick a datum or construction plane.", 34, 0, 1, "plane_pick"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(cn), tool_btn("From Face", "From Face\nA plane on a planar face.", 29, 0, 1, "plane_from"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(cn), tool_btn("Origin", "Origin\nA plane through the origin.", 35, 0, 1, "plane_org"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(cn), tool_btn("Through 3pt", "Through 3pt\nA plane through three points.", 36, 0, 1, "plane_3pt"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(cn), tool_btn("plane_offset", "Offset\nA plane parallel to the current one.", 30, 0, 0, "plane_off"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(cn), tool_btn("plane_angle", "Angle\nA plane at an angle.", 31, 0, 0, "plane_ang"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(cn), tool_btn("Flip", "Flip\nFlip the plane normal.", 32, 0, 1, "plane_flip"), FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(cn), tool_btn("sketch", "Sketch on Plane\nStart a sketch on the construction plane.", 33, 0, 0, "sketch_pln"), FALSE, FALSE, 0);
    add_tab(nb, "Construct", cn);

    GtkWidget *later = tab_box();
    gtk_box_pack_start(GTK_BOX(later), gtk_label_new("  Measure — later. No icon until the command exists."), FALSE, FALSE, 8);
    add_tab(nb, "Measure", later);
    GtkWidget *sf = tab_box();
    gtk_box_pack_start(GTK_BOX(sf), gtk_label_new("  Surface — later."), FALSE, FALSE, 8);
    add_tab(nb, "Surface", sf);
    GtkWidget *vw = tab_box();
    if (g_live) {
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("2D / 3D", "2D / 3D\nToggle sketch and model view.", 40, 0, 1, "mode"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("ISO", "ISO\nIsometric.", 41, 0, 1, "iso"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Top", "Top\nTop view.", 42, 0, 1, "view1"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Front", "Front\nFront view.", 43, 0, 1, "view2"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Right", "Right\nRight view.", 44, 0, 1, "view4"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Left", "Left\nLeft view.", 47, 0, 1, "view5"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Back", "Back\nBack view.", 48, 0, 1, "view6"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Bottom", "Bottom\nBottom view.", 49, 0, 1, "view7"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Grid", "Grid\nToggle the sketch grid.", 45, 0, 1, "grid"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Planes", "Planes\nToggle datum and construction planes.", 50, 0, 1, "planes"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Sketch", "Sketch\nToggle sketch curves in the 3D view.", 51, 0, 1, "skvis"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Wire", "Wire\nToggle wireframe.", 46, 0, 1, "wire"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), tool_btn("Hide", "Hide\nHide or show the solid. Planes and sketches stay.", 52, 0, 1, "bvis"), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(vw), gtk_label_new(" Solid"), FALSE, FALSE, 4);
        {
            GtkWidget *sc = gtk_scale_new_with_range(GTK_ORIENTATION_HORIZONTAL, 20, 100, 5);
            gtk_range_set_value(GTK_RANGE(sc), 100);
            gtk_scale_set_draw_value(GTK_SCALE(sc), TRUE);
            gtk_scale_set_value_pos(GTK_SCALE(sc), GTK_POS_RIGHT);
            gtk_widget_set_size_request(sc, 140, -1);
            gtk_widget_set_tooltip_text(sc, "Solid fill. 100 hides the sketch grid through the body. Lower lets that grid show through.");
            g_signal_connect(sc, "value-changed", G_CALLBACK(on_opac), NULL);
            gtk_box_pack_start(GTK_BOX(vw), sc, FALSE, FALSE, 0);
        }
    } else {
        gtk_box_pack_start(GTK_BOX(vw), gtk_label_new("  View stays words. ISO, Top, Front, and the rest have no icon in this set."), FALSE, FALSE, 8);
    }
    add_tab(nb, "View", vw);
    gtk_box_pack_start(GTK_BOX(root), nb, FALSE, FALSE, 0);

    GtkWidget *work = gtk_paned_new(GTK_ORIENTATION_HORIZONTAL);
    GtkWidget *side = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    gtk_widget_set_size_request(side, 230, -1);
    GtkWidget *nav = gtk_label_new("  WORK TREE");
    gtk_widget_set_name(nav, "navhdr");
    gtk_label_set_xalign(GTK_LABEL(nav), 0);
    gtk_box_pack_start(GTK_BOX(side), nav, FALSE, FALSE, 0);
    if (g_live) {
        g_fold_btn = gtk_button_new_with_label("Collapse");
        gtk_widget_set_name(g_fold_btn, "foldbar");
        gtk_widget_set_tooltip_text(g_fold_btn, "Collapse or expand the work tree");
        gtk_widget_set_hexpand(g_fold_btn, TRUE);
        g_signal_connect(g_fold_btn, "clicked", G_CALLBACK(on_tree_fold), NULL);
        gtk_box_pack_start(GTK_BOX(side), g_fold_btn, FALSE, FALSE, 0);
    }
    GtkWidget *tree = gtk_box_new(GTK_ORIENTATION_VERTICAL, 1);
    gtk_widget_set_margin_top(tree, 4);
    g_tree = tree;
    if (!g_live) {
        gtk_box_pack_start(GTK_BOX(tree), tree_head("▼  Part 1", 0), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(tree), tree_row(0), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(tree), tree_row(1), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(tree), tree_head("▼  Body 1", 0), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(tree), tree_row(2), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(tree), tree_row(3), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(tree), tree_row(4), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(tree), tree_row(5), FALSE, FALSE, 0);
        gtk_box_pack_start(GTK_BOX(side), tree, FALSE, FALSE, 0);
    } else {
        GtkWidget *scr = gtk_scrolled_window_new(NULL, NULL);
        gtk_widget_set_name(scr, "treescroll");
        gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(scr), GTK_POLICY_NEVER, GTK_POLICY_AUTOMATIC);
        gtk_container_add(GTK_CONTAINER(scr), tree);
        gtk_box_pack_start(GTK_BOX(side), scr, TRUE, TRUE, 0);
    }
    gtk_paned_pack1(GTK_PANED(work), side, FALSE, FALSE);

    GtkWidget *overlay = gtk_overlay_new();
    g_da = gtk_drawing_area_new();
    gtk_widget_set_hexpand(g_da, TRUE);
    gtk_widget_set_vexpand(g_da, TRUE);
    gtk_widget_set_can_focus(g_da, TRUE);
    gtk_widget_add_events(g_da, GDK_BUTTON_PRESS_MASK | GDK_BUTTON_RELEASE_MASK |
        GDK_POINTER_MOTION_MASK | GDK_BUTTON1_MOTION_MASK | GDK_BUTTON2_MOTION_MASK |
        GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK | GDK_LEAVE_NOTIFY_MASK);
    g_signal_connect(g_da, "draw", G_CALLBACK(on_draw), NULL);
    g_signal_connect(g_da, "button-press-event", G_CALLBACK(on_view_btn), NULL);
    g_signal_connect(g_da, "button-release-event", G_CALLBACK(on_view_btn), NULL);
    g_signal_connect(g_da, "motion-notify-event", G_CALLBACK(on_view_motion), NULL);
    g_signal_connect(g_da, "scroll-event", G_CALLBACK(on_live_scroll), NULL);
    g_signal_connect(g_da, "leave-notify-event", G_CALLBACK(on_view_leave), NULL);
    gtk_container_add(GTK_CONTAINER(overlay), g_da);

    g_card_box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_widget_set_name(g_card_box, "errcard");
    gtk_widget_set_halign(g_card_box, GTK_ALIGN_FILL);
    gtk_widget_set_valign(g_card_box, GTK_ALIGN_END);
    gtk_widget_set_margin_start(g_card_box, 12);
    gtk_widget_set_margin_end(g_card_box, 12);
    gtk_widget_set_margin_bottom(g_card_box, 12);
    g_card_ico = img_of("status_error", 22, 0);
    if (g_card_ico) gtk_box_pack_start(GTK_BOX(g_card_box), g_card_ico, FALSE, FALSE, 0);
    g_card_lab = gtk_label_new("");
    gtk_label_set_xalign(GTK_LABEL(g_card_lab), 0);
    gtk_label_set_line_wrap(GTK_LABEL(g_card_lab), TRUE);
    gtk_label_set_max_width_chars(GTK_LABEL(g_card_lab), 72);
    gtk_box_pack_start(GTK_BOX(g_card_box), g_card_lab, TRUE, TRUE, 0);
    GtkWidget *cx = gtk_button_new_with_label("×");
    gtk_widget_set_name(cx, "cardx");
    gtk_button_set_relief(GTK_BUTTON(cx), GTK_RELIEF_NONE);
    g_signal_connect(cx, "clicked", G_CALLBACK(on_card_x), NULL);
    gtk_box_pack_end(GTK_BOX(g_card_box), cx, FALSE, FALSE, 0);
    gtk_overlay_add_overlay(GTK_OVERLAY(overlay), g_card_box);
    gtk_paned_pack2(GTK_PANED(work), overlay, TRUE, FALSE);
    gtk_paned_set_position(GTK_PANED(work), 236);
    gtk_box_pack_start(GTK_BOX(root), work, TRUE, TRUE, 0);

    GtkWidget *dock = gtk_box_new(GTK_ORIENTATION_VERTICAL, 2);
    gtk_widget_set_name(dock, "tldock");
    GtkWidget *tlrow = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    GtkWidget *back = gtk_button_new_with_label("◀");
    GtkWidget *fwd = gtk_button_new_with_label("▶");
    gtk_widget_set_name(back, "tool-btn");
    gtk_widget_set_name(fwd, "tool-btn");
    gtk_widget_set_tooltip_text(back, "Back one step");
    gtk_widget_set_tooltip_text(fwd, "Forward one step");
    g_signal_connect(back, "clicked", G_CALLBACK(on_feat), GINT_TO_POINTER(0));
    /* Back/forward move the playhead without pretending a click on feature 0. */
    gtk_box_pack_start(GTK_BOX(tlrow), back, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(tlrow), fwd, FALSE, FALSE, 0);
    g_readout = gtk_label_new("timeline");
    gtk_widget_set_name(g_readout, "readout");
    gtk_label_set_xalign(GTK_LABEL(g_readout), 0);
    gtk_widget_set_size_request(g_readout, 280, -1);
    gtk_box_pack_start(GTK_BOX(tlrow), g_readout, FALSE, FALSE, 4);
    GtkWidget *prune = gtk_button_new_with_label("Prune");
    gtk_widget_set_tooltip_text(prune, g_live
        ? "Prune\nDrop the steps ahead of the playhead."
        : "Prune\nDrop the steps ahead of the playhead. Mock only shows the button.");
    gtk_widget_set_halign(prune, GTK_ALIGN_END);
    gtk_box_pack_end(GTK_BOX(tlrow), prune, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(dock), tlrow, FALSE, FALSE, 0);
    g_chips = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 4);
    if (g_live) {
        GtkWidget *cscr = gtk_scrolled_window_new(NULL, NULL);
        gtk_widget_set_name(cscr, "chipscroll");
        gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(cscr),
                                       GTK_POLICY_AUTOMATIC, GTK_POLICY_NEVER);
        gtk_scrolled_window_set_min_content_height(GTK_SCROLLED_WINDOW(cscr), 46);
        gtk_container_add(GTK_CONTAINER(cscr), g_chips);
        gtk_box_pack_start(GTK_BOX(dock), cscr, FALSE, FALSE, 0);
    } else {
        gtk_box_pack_start(GTK_BOX(dock), g_chips, FALSE, FALSE, 0);
    }
    gtk_box_pack_start(GTK_BOX(root), dock, FALSE, FALSE, 0);

    g_status = gtk_label_new("ready");
    gtk_widget_set_name(g_status, "statbar");
    gtk_label_set_xalign(GTK_LABEL(g_status), 0);
    gtk_box_pack_start(GTK_BOX(root), g_status, FALSE, FALSE, 0);

    /* Undo / redo step the playhead and clear the click box. */
    g_signal_handlers_disconnect_by_func(back, (gpointer)on_feat, GINT_TO_POINTER(0));
    g_signal_connect_swapped(back, "clicked", G_CALLBACK(+[](GtkWidget *) {
        if (g_live) { write_cmd("undo"); return; }
        int n = g_cursor - 1;
        if (n < 0) n = 0;
        g_cursor = n;
        g_sel = -1;
        style_rows();
        queue_chips();
        if (g_da) gtk_widget_queue_draw(g_da);
        refresh_status();
    }), back);
    g_signal_connect_swapped(fwd, "clicked", G_CALLBACK(+[](GtkWidget *) {
        if (g_live) { write_cmd("redo"); return; }
        int n = g_cursor + 1;
        if (n >= FEAT_N) n = FEAT_N - 1;
        g_cursor = n;
        g_sel = -1;
        style_rows();
        queue_chips();
        if (g_da) gtk_widget_queue_draw(g_da);
        refresh_status();
    }), fwd);
    g_signal_connect_swapped(prune, "clicked", G_CALLBACK(+[](GtkWidget *) {
        if (g_live) write_cmd("prune");
    }), prune);

    light_tool(ID_LINE);
    style_rows();
    rebuild_chips();
    refresh_status();
    gtk_widget_show_all(win);
    gtk_widget_hide(g_card_box);
    if (g_da) gtk_widget_grab_focus(g_da);
    if (g_live) {
        g_timeout_add(16, poll_tick, NULL);
        g_timeout_add(700, recover_stashes, NULL);
    }
    gtk_main();
    return 0;
}
