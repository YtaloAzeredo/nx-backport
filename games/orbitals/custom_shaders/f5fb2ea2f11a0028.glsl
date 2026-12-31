#version 450 core

layout (binding = 2, std140) uniform _fp_c5
{
    vec4 data[4096];
} fp_c5;

layout (binding = 3, std140) uniform _fp_c6
{
    vec4 data[4096];
} fp_c6;

layout (binding = 4, std140) uniform _fp_c4
{
    vec4 data[4096];
} fp_c4;

layout (binding = 0) uniform sampler2D post_buffer;
layout (binding = 1) uniform sampler2D film_grain;
layout (location = 0) in vec4 in_attr0;
layout (location = 4) in vec4 in_attr4;

layout (location = 0) out vec4 out_attr0;

float srgb_to_linear(float c)
{
    float curve = exp2(log2(fma(c, 0.947866976, 0.0521326847)) * 2.4000001);
    return c - 0.0404499993 <= 9.99999975e-06 ? c * 0.077399008 : curve;
}

float linear_to_srgb(float c)
{
    float curve = fma(exp2(log2(abs(c)) * 0.416666657), 1.05499995, -0.0549999997);
    return c < 0.00313066994 ? c * 12.9200001 : curve;
}

void main()
{
    vec2 uv = in_attr4.xy * in_attr4.zw;
    vec4 view = fp_c5.data[149];
    vec4 film = fp_c6.data[0];
    float scale = fma(clamp(0.00100000005 * view.x, 0.0, 1.0), 0.75, 0.25);
    vec2 texel_step = scale * view.zw;
    vec2 mid = clamp(uv, 0.0, 1.0);
    vec2 reach = (scale * film.y) * view.zw;
    vec2 hlo = clamp(uv - reach, 0.0, 1.0);
    vec2 hhi = clamp(uv + reach, 0.0, 1.0);
    float frame = floor(fp_c5.data[163].z * 12.0);
    float wrapped = fma(floor(abs(frame) * 4.62962962e-05), -21600.0, abs(frame));
    float shift = (frame < 0.0 ? -wrapped : wrapped) * 0.0833333358;
    vec2 grain_uv = vec2(fma(uv.x, 0.00100000005 * view.x, shift), fma(uv.y, 0.00100000005 * view.y, shift)) * film.x;

    vec4 centre = texture(post_buffer, uv);
    float r0 = texture(post_buffer, hlo).x;
    float r1 = texture(post_buffer, vec2(mid.x, hlo.y)).x;
    float r2 = texture(post_buffer, vec2(hhi.x, hlo.y)).x;
    float r3 = texture(post_buffer, vec2(hlo.x, mid.y)).x;
    float r4 = texture(post_buffer, vec2(hhi.x, mid.y)).x;
    float r5 = texture(post_buffer, vec2(hlo.x, hhi.y)).x;
    float r6 = texture(post_buffer, vec2(mid.x, hhi.y)).x;
    float r7 = texture(post_buffer, hhi).x;
    vec3 grain = texture(film_grain, grain_uv).xyz;

    vec3 box;
    vec2 lo = uv - texel_step * 0.666666687;
    vec2 hi = uv + texel_step * 0.666666687;
    if (scale == 1.0 && vec2(textureSize(post_buffer, 0)) == view.xy && all(greaterThan(lo, vec2(0.0))) &&
        all(lessThan(hi, vec2(1.0))))
    {
        vec3 b0 = texture(post_buffer, lo).xyz;
        vec3 b1 = texture(post_buffer, vec2(hi.x, lo.y)).xyz;
        vec3 b2 = texture(post_buffer, vec2(lo.x, hi.y)).xyz;
        vec3 b3 = texture(post_buffer, hi).xyz;
        box = (b0 + b1 + b2 + b3) * 0.25;
    }
    else
    {
        vec2 blo = clamp(uv - texel_step, 0.0, 1.0);
        vec2 bhi = clamp(uv + texel_step, 0.0, 1.0);
        vec3 b0 = texture(post_buffer, blo).xyz;
        vec3 b1 = texture(post_buffer, vec2(mid.x, blo.y)).xyz;
        vec3 b2 = texture(post_buffer, vec2(bhi.x, blo.y)).xyz;
        vec3 b3 = texture(post_buffer, vec2(blo.x, mid.y)).xyz;
        vec3 b4 = texture(post_buffer, vec2(bhi.x, mid.y)).xyz;
        vec3 b5 = texture(post_buffer, vec2(blo.x, bhi.y)).xyz;
        vec3 b6 = texture(post_buffer, vec2(mid.x, bhi.y)).xyz;
        vec3 b7 = texture(post_buffer, bhi).xyz;
        box = (centre.xyz + b0 + b1 + b2 + b3 + b4 + b5 + b6 + b7) * 0.111111112;
    }
    vec3 lin = vec3(srgb_to_linear(box.x), srgb_to_linear(box.y), srgb_to_linear(box.z));

    float knee = max(film.w, 9.99999975e-06);
    float inv_knee = 1.0 / knee;
    float gain = 0.899999976 * inv_knee;
    float bias = (knee - film.z) * inv_knee;
    float glow = clamp(fma(centre.x, gain, bias), 0.0, 1.0) + clamp(fma(r0, gain, bias), 0.0, 1.0) +
                 clamp(fma(r1, gain, bias), 0.0, 1.0) + clamp(fma(r2, gain, bias), 0.0, 1.0) +
                 clamp(fma(r3, gain, bias), 0.0, 1.0) + clamp(fma(r4, gain, bias), 0.0, 1.0) +
                 clamp(fma(r5, gain, bias), 0.0, 1.0) + clamp(fma(r6, gain, bias), 0.0, 1.0) +
                 clamp(fma(r7, gain, bias), 0.0, 1.0);
    float halation = clamp(clamp(glow * 0.222222224, 0.0, 1.0) - max(lin.x, max(lin.y, lin.z)), 0.0, 1.0);
    vec3 col = fma(vec3(halation), fp_c6.data[1].xyz, lin);

    float amount = fma(max(col.x, max(col.y, col.z)), -0.649999976, 1.0) * fp_c6.data[1].w;
    vec3 grained = col * fma(vec3(amount), grain - 1.0, vec3(1.0));
    vec3 lifted = col * fp_c6.data[2].x;
    vec3 rgb = in_attr0.xyz * max(vec3(0.0), 1.0 - (1.0 - grained) * (1.0 - lifted));

    float alpha = in_attr0.w;
    if (fp_c4.data[1].x != 0.0)
    {
        alpha *= 0.449999988;
    }
    vec4 gamma = fp_c4.data[0];
    if (gamma.w != 1.0)
    {
        rgb = clamp(fma(rgb - 0.25, vec3(gamma.w), vec3(0.25)), 0.0, 1.0);
    }
    if (gamma.y == 1.0)
    {
        out_attr0 = vec4(rgb, alpha);
        return;
    }
    if (gamma.x != 1.0)
    {
        rgb = exp2(log2(abs(rgb)) * gamma.x);
    }
    else
    {
        rgb = abs(rgb);
    }
    out_attr0 = vec4(linear_to_srgb(rgb.x), linear_to_srgb(rgb.y), linear_to_srgb(rgb.z), alpha);
}
