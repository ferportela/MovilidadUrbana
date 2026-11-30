#version 300 es
precision highp float;

// Based on fs_phong.glsl (Graphics/assets/shaders). The light is the sun; the
// model colors come from each vertex instead of u_ambientColor/u_diffuseColor,
// and the traffic lights add point lights with attenuation, as in
// fs_multi_lights_attenuation.glsl.

in vec3 v_normal;
in vec3 v_surfaceToLight;
in vec3 v_surfaceToView;
in vec4 v_color;
in vec3 v_surfaceWorldPosition;

// Scene uniforms
uniform vec4 u_ambientLight;
uniform vec4 u_diffuseLight;
uniform vec4 u_specularLight;

// Model uniforms
uniform float u_shininess;

// Traffic light lights: one point light per traffic light, with the color of its lit lens
const int NUM_LIGHTS = 64;
uniform int u_numLights;
uniform vec3 u_pointLightWorldPosition[NUM_LIGHTS];
uniform vec4 u_pointLightColor[NUM_LIGHTS];

// Attenuation values for the lights, and distance at which they reach 0
uniform float u_constant;
uniform float u_linear;
uniform float u_quadratic;
uniform float u_lightRange;

out vec4 outColor;

void main() {
    // The lit lenses of the traffic lights have alpha 0:
    // they are drawn without shading so their color is always visible.
    if (v_color.a < 0.5) {
        outColor = vec4(v_color.rgb * 1.15, 1.0);
        return;
    }

    // v_normal must be normalized because the shader will interpolate
    // it for each fragment
    vec3 normal = normalize(v_normal);

    // Normalize the other incoming vectors
    vec3 surfToLigthDirection = normalize(v_surfaceToLight);
    vec3 surfToViewDirection = normalize(v_surfaceToView);

    // Finding the reflection vector
    // https://en.wikipedia.org/wiki/Phong_reflection_model
    vec3 reflectionVector = (2.0 * dot(surfToLigthDirection, normal)
        * normal - surfToLigthDirection);

    float diffuse = max(dot(normal, surfToLigthDirection), 0.0);
    float specular = 0.0;
    if (diffuse > 0.0) {
        float specular_dot = dot(surfToViewDirection, reflectionVector);
        if (specular_dot > 0.0) {
            specular = pow(specular_dot, u_shininess);
        }
    }

    // Compute the three parts of the Phong lighting model
    // (the specular color of the models is white)
    vec4 ambientColor = v_color * u_ambientLight;
    vec4 diffuseColor = diffuse * v_color * u_diffuseLight;
    vec4 specularColor = specular * u_specularLight;

    vec4 color = ambientColor + diffuseColor + specularColor;

    // Traffic light lights: the same Phong model for each one, with attenuation
    for (int i = 0; i < NUM_LIGHTS; i++) {
        if (i >= u_numLights) break;

        vec3 surfaceToPointLight = u_pointLightWorldPosition[i] - v_surfaceWorldPosition;
        float distance = length(surfaceToPointLight);
        if (distance > u_lightRange) continue;
        float attenuation = (1.0 - smoothstep(0.0, u_lightRange, distance))
            / (u_constant + u_linear * distance + u_quadratic * (distance * distance));

        vec3 surfToPointLightDirection = surfaceToPointLight / distance;
        vec3 pointReflectionVector = (2.0 * dot(surfToPointLightDirection, normal)
            * normal - surfToPointLightDirection);

        float pointDiffuse = max(dot(normal, surfToPointLightDirection), 0.0);
        float pointSpecular = 0.0;
        if (pointDiffuse > 0.0) {
            pointSpecular = pow(max(dot(surfToViewDirection, pointReflectionVector), 0.0), 20.0);
        }

        color += u_pointLightColor[i] * attenuation * (pointDiffuse * v_color + 0.5 * pointSpecular);
    }

    outColor = vec4(color.rgb, 1.0);
}
