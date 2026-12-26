#include <stdio.h>
#include "o2n/log.h"
#include "o2n/nvn_fmt.h"

typedef struct {
    uint32_t item;
    const char *name;
} InfoLimit;

static const InfoLimit k_limits[] = {
    {O2N_NVN_INFO_MAX_TEXTURE_SIZE, "texture size"},
    {O2N_NVN_INFO_MAX_CUBE_MAP_SIZE, "cube map size"},
    {O2N_NVN_INFO_MAX_TEXTURE_LAYERS, "texture layers"},
};

int o2n_nvn_info_selftest(char *err, size_t errsz)
{
    int32_t v[sizeof(k_limits) / sizeof(k_limits[0])];
    for (size_t i = 0; i < sizeof(k_limits) / sizeof(k_limits[0]); i++) {
        if (!o2n_nvn_device_info(k_limits[i].item, &v[i]) || v[i] <= 0) {
            snprintf(err, errsz, "NVN device item 0x%x (max %s) has no limit",
                     (unsigned)k_limits[i].item, k_limits[i].name);
            O2N_ERR("selftest: %s", err);
            return -1;
        }
    }
    O2N_INFO("selftest: NVN texture limits: size %d, cube map %d, layers %d", (int)v[0], (int)v[1],
             (int)v[2]);
    return 0;
}
