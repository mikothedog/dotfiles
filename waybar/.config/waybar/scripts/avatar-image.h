#pragma once

#include <gtk/gtk.h>

// GTK 3 uses the GdkPixbuf animation API, deprecated in newer GdkPixbuf.
G_GNUC_BEGIN_IGNORE_DEPRECATIONS
static GtkWidget *avatar_image(const char *file, int width, int height)
{
    g_autofree char *path = g_build_filename(g_get_user_config_dir(), "assets", file, NULL);
    g_autoptr(GError) error = NULL;
    GdkPixbufAnimation *source = gdk_pixbuf_animation_new_from_file(path, &error);
    if (!source) {
        g_warning("Waybar avatar: %s", error->message);
        return NULL;
    }

    // Both shared GIFs have 20 frames at 25 fps. Cache only the small frames
    // and let GtkImage play them at half speed. Nearest keeps alpha binary.
    GTimeVal time = {0, 0};
    GdkPixbufAnimationIter *iter = gdk_pixbuf_animation_get_iter(source, &time);
    GdkPixbufSimpleAnim *spin = gdk_pixbuf_simple_anim_new(width, height, 12.5);
    gdk_pixbuf_simple_anim_set_loop(spin, TRUE);
    for (int i = 0; i < 20; i++) {
        GdkPixbuf *frame = gdk_pixbuf_animation_iter_get_pixbuf(iter);
        g_autoptr(GdkPixbuf) small = gdk_pixbuf_scale_simple(frame, width, height, GDK_INTERP_NEAREST);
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
