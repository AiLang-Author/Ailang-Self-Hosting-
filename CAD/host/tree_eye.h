/* Work-tree visibility mark. The kernel still writes "+ " and "- ".
 * The shell draws an eye and does not show those two characters.
 * Copyright (c) 2025-2026 Sean Collins, 2 Paws Machine and Engineering.
 * Licensed under the Sean Collins Software License (SCSL v1.0).
 */
#ifndef CAD_TREE_EYE_H
#define CAD_TREE_EYE_H

#include <stdio.h>

/* 0 = no eye. 1 = shown. 2 = hidden.
 * text receives the label with a leading "+ " or "- " removed. */
static int tree_eye_code(const char *lab, char *text, size_t n) {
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

/* Icon Library names when the theme has them.
 * Otherwise the Adwaita names for the same two eyes. */
static const char *tree_eye_icon(int code, int has_open_new, int has_shut_new) {
    if (code == 1) {
        if (has_open_new) return "eye-open-negative-filled-symbolic";
        return "view-reveal-symbolic";
    }
    if (code == 2) {
        if (has_shut_new) return "eye-not-looking-symbolic";
        return "view-conceal-symbolic";
    }
    return 0;
}

#endif
