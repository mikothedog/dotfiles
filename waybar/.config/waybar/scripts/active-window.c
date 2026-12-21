#include <gio/gio.h>
#include <gio/gunixinputstream.h>
#include <gtk/gtk.h>
#include <json-glib/json-glib.h>

/* Waybar CFFI v1 ABI. This module takes no CFFI-specific options. */
typedef struct wbcffi_module wbcffi_module;
typedef struct {
    wbcffi_module *obj;
    const char *waybar_version;
    GtkContainer *(*get_root_widget)(wbcffi_module *);
    void (*queue_update)(wbcffi_module *);
} wbcffi_init_info;
typedef struct {
    const char *key;
    const char *value;
} wbcffi_config_entry;
size_t wbcffi_version = 1;

typedef struct {
    GtkWidget *root;
    GtkWidget *title;
    GtkWidget *details;
    GSubprocess *watcher;
    guint watch_source;
    gulong click_handler;
    gchar *address;
    gint64 pid;
} WindowCard;

static void render(WindowCard *card, const gchar *line)
{
    g_clear_pointer(&card->address, g_free);
    card->pid = 0;
    g_autoptr(JsonParser) parser = json_parser_new();
    if (line && json_parser_load_from_data(parser, line, -1, NULL) &&
        JSON_NODE_HOLDS_OBJECT(json_parser_get_root(parser))) {
        JsonObject *data = json_node_get_object(json_parser_get_root(parser));
        const gchar *address = json_object_get_string_member_with_default(data, "address", NULL);
        const gint64 pid = json_object_get_int_member_with_default(data, "pid", 0);
        if (address && pid > 0) {
            card->address = g_strdup(address);
            card->pid = pid;
            const gchar *title = json_object_get_string_member_with_default(data, "line", "");
            const gchar *details = json_object_get_string_member_with_default(data, "details", "");
            const gchar *tooltip = json_object_get_string_member_with_default(data, "tooltip", "");
            gtk_label_set_text(GTK_LABEL(card->title), title);
            gtk_label_set_text(GTK_LABEL(card->details), details);
            gtk_widget_set_visible(card->details, *details != '\0');
            gtk_widget_set_tooltip_text(card->root, *tooltip ? tooltip : NULL);
            gtk_widget_show(card->root);
            return;
        }
    }
    gtk_widget_set_tooltip_text(card->root, NULL);
    gtk_label_set_text(GTK_LABEL(card->title), "No active window");
    gtk_widget_hide(card->details);
}

static gboolean read_watcher(GIOChannel *pipe, GIOCondition condition, gpointer userdata)
{
    WindowCard *card = userdata;
    g_autofree gchar *line = NULL;
    GIOStatus status = g_io_channel_read_line(pipe, &line, NULL, NULL, NULL);
    if (status == G_IO_STATUS_NORMAL) {
        render(card, line);
        return G_SOURCE_CONTINUE;
    }
    if (status == G_IO_STATUS_AGAIN && !(condition & (G_IO_HUP | G_IO_ERR | G_IO_NVAL)))
        return G_SOURCE_CONTINUE;
    render(card, NULL);
    card->watch_source = 0;
    return G_SOURCE_REMOVE;
}

static gboolean click_window(GtkWidget *widget, GdkEventButton *event, gpointer userdata)
{
    (void)widget;
    WindowCard *card = userdata;
    if (event->type != GDK_BUTTON_PRESS || !card->address ||
        (event->button != 1 && event->button != 2))
        return FALSE;
    const gchar *action = event->button == 1 ? "focus" : "close";
    g_autofree gchar *pid = g_strdup_printf("%" G_GINT64_FORMAT, card->pid);
    g_autoptr(GError) error = NULL;
    g_autofree gchar *helper = g_build_filename(g_get_user_config_dir(), "waybar", "scripts", "active-window.py", NULL);
    g_autoptr(GSubprocess) child = g_subprocess_new(
        G_SUBPROCESS_FLAGS_NONE, &error, "python3", helper, action, card->address, pid, NULL);
    if (!child)
        g_warning("Waybar active window: %s", error->message);
    return TRUE;
}

void *wbcffi_init(const wbcffi_init_info *info, const wbcffi_config_entry *config, size_t config_len)
{
    (void)config;
    (void)config_len;
    g_autoptr(GError) error = NULL;
    g_autofree gchar *helper = g_build_filename(g_get_user_config_dir(), "waybar", "scripts", "active-window.py", NULL);
    GSubprocess *watcher = g_subprocess_new(
        G_SUBPROCESS_FLAGS_STDOUT_PIPE, &error, "python3", helper, "watch", NULL);
    if (!watcher) {
        g_warning("Waybar active window: %s", error->message);
        return NULL;
    }
    WindowCard *card = g_new0(WindowCard, 1);
    card->watcher = watcher;
    card->root = GTK_WIDGET(info->get_root_widget(info->obj));
    g_object_ref(card->root);

    GtkWidget *box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    gtk_widget_set_name(box, "active-window");
    gtk_widget_set_valign(box, GTK_ALIGN_FILL);
    card->title = gtk_label_new("No active window");
    card->details = gtk_label_new("");
    gtk_label_set_ellipsize(GTK_LABEL(card->title), PANGO_ELLIPSIZE_END);
    gtk_label_set_width_chars(GTK_LABEL(card->title), 32);
    gtk_label_set_max_width_chars(GTK_LABEL(card->title), 32);
    gtk_label_set_ellipsize(GTK_LABEL(card->details), PANGO_ELLIPSIZE_END);
    gtk_label_set_max_width_chars(GTK_LABEL(card->details), 32);
    gtk_style_context_add_class(gtk_widget_get_style_context(card->details), "details");
    gtk_label_set_xalign(GTK_LABEL(card->title), 0.0);
    gtk_label_set_xalign(GTK_LABEL(card->details), 0.0);
    GtkWidget *labels = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    gtk_box_set_center_widget(GTK_BOX(box), labels);
    gtk_box_pack_start(GTK_BOX(labels), card->title, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(labels), card->details, FALSE, FALSE, 0);
    gtk_container_add(GTK_CONTAINER(card->root), box);
    gtk_widget_show_all(box);
    gtk_widget_set_no_show_all(card->details, TRUE);
    gtk_widget_hide(card->details);
    gtk_widget_add_events(card->root, GDK_BUTTON_PRESS_MASK);
    card->click_handler = g_signal_connect(card->root, "button-press-event", G_CALLBACK(click_window), card);

    GInputStream *output = g_subprocess_get_stdout_pipe(card->watcher);
    gint fd = g_unix_input_stream_get_fd(G_UNIX_INPUT_STREAM(output));
    g_autoptr(GIOChannel) pipe = g_io_channel_unix_new(fd);
    g_io_channel_set_flags(pipe, G_IO_FLAG_NONBLOCK, NULL);
    card->watch_source = g_io_add_watch(pipe, G_IO_IN | G_IO_HUP | G_IO_ERR | G_IO_NVAL, read_watcher, card);
    return card;
}

void wbcffi_deinit(void *instance)
{
    WindowCard *card = instance;
    if (card->watch_source)
        g_source_remove(card->watch_source);
    g_signal_handler_disconnect(card->root, card->click_handler);
    g_subprocess_force_exit(card->watcher);
    g_object_unref(card->watcher);
    g_object_unref(card->root);
    g_free(card->address);
    g_free(card);
}
