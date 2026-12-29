#include "waybar-cffi.h"
#include "avatar-image.h"

size_t wbcffi_version = 1;

static void toggle_menu(GtkButton *button, gpointer data)
{
    (void)button;
    (void)data;
    g_autofree char *path = g_build_filename(g_get_user_config_dir(), "waybar", "scripts",
                                            "avatar-menu.sh", NULL);
    g_autoptr(GError) error = NULL;
    g_autoptr(GSubprocess) child = g_subprocess_new(G_SUBPROCESS_FLAGS_NONE, &error, path, NULL);
    if (!child)
        g_warning("Waybar avatar: %s", error->message);
}

void *wbcffi_init(const wbcffi_init_info *info, const wbcffi_config_entry *config, size_t config_len)
{
    (void)config;
    (void)config_len;
    GtkWidget *button = gtk_button_new();
    gtk_widget_set_name(button, "avatar");
    gtk_widget_set_tooltip_text(button, "Toggle menu (Super+O)");
    GtkWidget *image = avatar_image("avatar-spin.gif", 32, 27);
    if (!image)
        image = gtk_image_new_from_icon_name("open-menu-symbolic", GTK_ICON_SIZE_BUTTON);
    gtk_button_set_image(GTK_BUTTON(button), image);
    gtk_button_set_always_show_image(GTK_BUTTON(button), TRUE);

    g_signal_connect(button, "clicked", G_CALLBACK(toggle_menu), NULL);
    gtk_container_add(info->get_root_widget(info->obj), button);
    gtk_widget_show_all(button);
    return g_object_ref(button);
}

void wbcffi_deinit(void *instance)
{
    gtk_widget_destroy(GTK_WIDGET(instance));
    g_object_unref(instance);
}
