#include "waybar-cffi.h"

size_t wbcffi_version = 1;

static GtkWidget *avatar_image(void)
{
    g_autofree char *path = g_build_filename(g_get_user_config_dir(), "assets", "avatar-spin.gif", NULL);
    g_autofree char *data = NULL;
    g_autoptr(GError) error = NULL;
    gsize length;
    g_autoptr(GdkPixbufLoader) loader = gdk_pixbuf_loader_new();
    // Preserve the 399 x 337 GIF's aspect ratio inside the 36px bar.
    gdk_pixbuf_loader_set_size(loader, 32, 27);
    gboolean loaded = g_file_get_contents(path, &data, &length, &error) &&
        gdk_pixbuf_loader_write(loader, (guchar *)data, length, &error);
    // GTK 3 uses GdkPixbufAnimation even with newer GdkPixbuf releases.
    G_GNUC_BEGIN_IGNORE_DEPRECATIONS
    if (gdk_pixbuf_loader_close(loader, loaded ? &error : NULL) && loaded)
        return gtk_image_new_from_animation(gdk_pixbuf_loader_get_animation(loader));

    G_GNUC_END_IGNORE_DEPRECATIONS
    g_warning("Waybar avatar: %s", error->message);
    return gtk_image_new_from_icon_name("open-menu-symbolic", GTK_ICON_SIZE_BUTTON);
}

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
    return g_object_ref(button);
}

void wbcffi_deinit(void *instance)
{
    gtk_widget_destroy(GTK_WIDGET(instance));
    g_object_unref(instance);
}
