#include <gio/gunixinputstream.h>
#include <json-glib/json-glib.h>

#include "avatar-image.h"
#include "waybar-cffi.h"

size_t wbcffi_version = 1;

typedef struct {
    GtkWidget *box, *label, *image, *prefix;
    GSubprocess *watcher;
    guint source;
    char *state;
} Codex;

static void set_working(Codex *card, gboolean working)
{
    if (working && !card->image) {
        card->image = avatar_image("avatar-miko-spin.gif", 30, 26);
        if (!card->image)
            return;
        gtk_box_pack_start(GTK_BOX(card->box), card->image, FALSE, FALSE, 0);
    }

    gtk_widget_set_visible(card->prefix, !working);
    if (card->image)
        gtk_widget_set_visible(card->image, working);
}

static void render(Codex *card, const char *line)
{
    g_autoptr(JsonParser) parser = json_parser_new();
    if (!json_parser_load_from_data(parser, line, -1, NULL) ||
        !JSON_NODE_HOLDS_OBJECT(json_parser_get_root(parser)))
        return;
    JsonObject *data = json_node_get_object(json_parser_get_root(parser));
    set_working(card, json_object_get_boolean_member_with_default(data, "working", FALSE));
    const char *text = json_object_get_string_member_with_default(data, "text", "");
    const char *tooltip = json_object_get_string_member_with_default(data, "tooltip", NULL);
    GtkStyleContext *style = gtk_widget_get_style_context(card->box);
    if (card->state) {
        gtk_style_context_remove_class(style, card->state);
        g_free(card->state);
    }
    card->state = g_strdup(json_object_get_string_member_with_default(data, "class", NULL));
    if (card->state)
        gtk_style_context_add_class(style, card->state);
    gtk_label_set_text(GTK_LABEL(card->label), g_str_has_prefix(text, "CX ") ? text + 3 : text);
    gtk_widget_set_tooltip_text(card->box, tooltip);
    gtk_widget_set_visible(card->box, *text != '\0');
}

static gboolean start_watcher(gpointer data);

static gboolean read_quota(GIOChannel *pipe, GIOCondition condition, gpointer data)
{
    Codex *card = data;
    g_autofree char *line = NULL;
    GIOStatus status = g_io_channel_read_line(pipe, &line, NULL, NULL, NULL);
    if (status == G_IO_STATUS_NORMAL) {
        render(card, line);
        return G_SOURCE_CONTINUE;
    }
    if (status == G_IO_STATUS_AGAIN && !(condition & (G_IO_HUP | G_IO_ERR | G_IO_NVAL)))
        return G_SOURCE_CONTINUE;
    set_working(card, FALSE);
    g_clear_object(&card->watcher);
    card->source = g_timeout_add_seconds(10, start_watcher, card);
    return G_SOURCE_REMOVE;
}

static gboolean start_watcher(gpointer data)
{
    Codex *card = data;
    g_autofree char *path = g_build_filename(g_get_user_config_dir(), "waybar", "scripts",
                                            "mikocodex.py", NULL);
    g_autoptr(GError) error = NULL;
    card->watcher = g_subprocess_new(G_SUBPROCESS_FLAGS_STDOUT_PIPE, &error, "python3", path, NULL);
    if (!card->watcher) {
        g_warning("Waybar MikoCodex: %s", error->message);
        card->source = g_timeout_add_seconds(10, start_watcher, card);
        return G_SOURCE_REMOVE;
    }
    GInputStream *stream = g_subprocess_get_stdout_pipe(card->watcher);
    g_autoptr(GIOChannel) pipe = g_io_channel_unix_new(g_unix_input_stream_get_fd(G_UNIX_INPUT_STREAM(stream)));
    g_io_channel_set_flags(pipe, G_IO_FLAG_NONBLOCK, NULL);
    card->source = g_io_add_watch(pipe, G_IO_IN | G_IO_HUP | G_IO_ERR | G_IO_NVAL, read_quota, card);
    return G_SOURCE_REMOVE;
}

void *wbcffi_init(const wbcffi_init_info *info, const wbcffi_config_entry *config, size_t config_len)
{
    (void)config;
    (void)config_len;
    Codex *card = g_new0(Codex, 1);
    card->box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 4);
    gtk_widget_set_name(card->box, "mikocodex");
    gtk_widget_set_no_show_all(card->box, TRUE);
    card->prefix = gtk_label_new("CX");
    gtk_box_pack_start(GTK_BOX(card->box), card->prefix, FALSE, FALSE, 0);
    gtk_widget_show(card->prefix);
    card->label = gtk_label_new(NULL);
    gtk_box_pack_end(GTK_BOX(card->box), card->label, FALSE, FALSE, 0);
    gtk_widget_show(card->label);
    gtk_container_add(info->get_root_widget(info->obj), card->box);
    start_watcher(card);
    return card;
}

void wbcffi_deinit(void *instance)
{
    Codex *card = instance;
    g_source_remove(card->source);
    if (card->watcher) {
        g_subprocess_force_exit(card->watcher);
        g_object_unref(card->watcher);
    }
    g_free(card->state);
    g_free(card);
}
