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
    gtk_button_set_image(GTK_BUTTON(button), avatar_image());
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
