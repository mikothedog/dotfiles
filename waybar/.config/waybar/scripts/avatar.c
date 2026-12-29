#include "waybar-cffi.h"

size_t wbcffi_version = 1;

// GTK 3 uses the GdkPixbuf animation API, deprecated in newer GdkPixbuf.
G_GNUC_BEGIN_IGNORE_DEPRECATIONS
static GtkWidget *avatar_image(void)
{
    g_autofree char *path = g_build_filename(g_get_user_config_dir(), "assets", "avatar-spin.gif", NULL);
    g_autoptr(GError) error = NULL;
    GdkPixbufAnimation *source = gdk_pixbuf_animation_new_from_file(path, &error);
    if (!source) {
        g_warning("Waybar avatar: %s", error->message);
        return gtk_image_new_from_icon_name("open-menu-symbolic", GTK_ICON_SIZE_BUTTON);
    }

    // avatar-spin.gif has 20 frames at 25 fps. Cache only the small frames
    // and let GtkImage play them at half speed. Nearest keeps alpha binary.
    GTimeVal time = {0, 0};
    GdkPixbufAnimationIter *iter = gdk_pixbuf_animation_get_iter(source, &time);
    GdkPixbufSimpleAnim *spin = gdk_pixbuf_simple_anim_new(32, 27, 12.5);
    gdk_pixbuf_simple_anim_set_loop(spin, TRUE);
    for (int i = 0; i < 20; i++) {
        GdkPixbuf *frame = gdk_pixbuf_animation_iter_get_pixbuf(iter);
        g_autoptr(GdkPixbuf) small = gdk_pixbuf_scale_simple(frame, 32, 27, GDK_INTERP_NEAREST);
        gdk_pixbuf_simple_anim_add_frame(spin, small);
        g_time_val_add(&time, 40000);
        gdk_pixbuf_animation_iter_advance(iter, &time);
    }
    g_object_unref(iter);
    g_object_unref(source);
    GtkWidget *image = gtk_image_new_from_animation(GDK_PIXBUF_ANIMATION(spin));
    g_object_unref(spin);
    return image;
}
G_GNUC_END_IGNORE_DEPRECATIONS

static void launch(GtkMenuItem *item, gpointer action)
{
    (void)item;
    const char *script = action;
    g_autofree char *path = g_build_filename(g_get_user_config_dir(), "waybar", "scripts", script, NULL);
    g_autoptr(GError) error = NULL;
    g_autoptr(GSubprocess) child = g_str_equal(script, "right-group.py")
        ? g_subprocess_new(G_SUBPROCESS_FLAGS_NONE, &error, "python3", path, "pick-theme", NULL)
        : g_subprocess_new(G_SUBPROCESS_FLAGS_NONE, &error, path, NULL);
    if (!child)
        g_warning("Waybar avatar: %s", error->message);
}

typedef struct {
    GtkWidget *button;
    GDBusConnection *bus;
    guint subscription;
} Avatar;

static void toggle_menu(GDBusConnection *bus, const char *sender, const char *path,
                        const char *interface, const char *signal, GVariant *args, gpointer data)
{
    (void)bus;
    (void)sender;
    (void)path;
    (void)interface;
    (void)signal;
    (void)args;
    GtkWidget *button = GTK_WIDGET(data);
    GtkMenu *menu = gtk_menu_button_get_popup(GTK_MENU_BUTTON(button));
    if (gtk_widget_get_mapped(GTK_WIDGET(menu))) {
        gtk_menu_popdown(menu);
        return;
    }
    if (!gtk_widget_get_mapped(button))
        return;

    // Hyprland consumes the shortcut, so supply GTK with a keyboard trigger.
    GdkSeat *seat = gdk_display_get_default_seat(gtk_widget_get_display(button));
    GdkEvent *event = gdk_event_new(GDK_KEY_PRESS);
    event->key.window = g_object_ref(gtk_widget_get_window(button));
    event->key.keyval = GDK_KEY_o;
    gdk_event_set_device(event, gdk_seat_get_keyboard(seat));
    gtk_menu_popup_at_widget(menu, button, GDK_GRAVITY_SOUTH_EAST,
                             GDK_GRAVITY_NORTH_EAST, event);
    gdk_event_free(event);
    gtk_menu_shell_select_first(GTK_MENU_SHELL(menu), TRUE);
}

void *wbcffi_init(const wbcffi_init_info *info, const wbcffi_config_entry *config, size_t config_len)
{
    (void)config;
    (void)config_len;
    GtkWidget *button = gtk_menu_button_new();
    gtk_widget_set_name(button, "avatar");
    gtk_widget_set_tooltip_text(button, "MikoCal · MikoTask · Theme Switcher");
    gtk_button_set_image(GTK_BUTTON(button), avatar_image());
    gtk_button_set_always_show_image(GTK_BUTTON(button), TRUE);

    GtkWidget *menu = gtk_menu_new();
    gtk_widget_set_name(menu, "avatar-menu");
    const char *entries[][2] = {
        {"MikoCal", "mikocal-toggle.sh"},
        {"MikoTask", "mikotask-toggle.sh"},
        {"Theme Switcher", "right-group.py"},
    };
    for (guint i = 0; i < G_N_ELEMENTS(entries); i++) {
        GtkWidget *item = gtk_menu_item_new_with_label(entries[i][0]);
        g_signal_connect(item, "activate", G_CALLBACK(launch), (gpointer)entries[i][1]);
        gtk_menu_shell_append(GTK_MENU_SHELL(menu), item);
    }
    gtk_widget_show_all(menu);
    gtk_menu_button_set_popup(GTK_MENU_BUTTON(button), menu);
    gtk_container_add(info->get_root_widget(info->obj), button);
    gtk_widget_show_all(button);
    Avatar *avatar = g_new0(Avatar, 1);
    avatar->button = g_object_ref(button);
    g_autoptr(GError) error = NULL;
    avatar->bus = g_bus_get_sync(G_BUS_TYPE_SESSION, NULL, &error);
    if (avatar->bus)
        avatar->subscription = g_dbus_connection_signal_subscribe(
            avatar->bus, NULL, "local.waybar.Avatar", "Toggle", "/local/waybar/Avatar",
            NULL, G_DBUS_SIGNAL_FLAGS_NONE, toggle_menu, button, NULL);
    else
        g_warning("Waybar avatar shortcut: %s", error->message);
    return avatar;
}

void wbcffi_deinit(void *instance)
{
    Avatar *avatar = instance;
    if (avatar->bus) {
        g_dbus_connection_signal_unsubscribe(avatar->bus, avatar->subscription);
        g_object_unref(avatar->bus);
    }
    gtk_widget_destroy(avatar->button);
    g_object_unref(avatar->button);
    g_free(avatar);
}
