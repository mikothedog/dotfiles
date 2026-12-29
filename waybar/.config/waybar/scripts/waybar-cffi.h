#pragma once

#include <gtk/gtk.h>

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
