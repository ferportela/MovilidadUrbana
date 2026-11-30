#version 300 es
// Based on vs_phong.glsl (Graphics/assets/shaders). Adds the color of each
// vertex (Kd of the MTL) and the world position, for the traffic light lights.
in vec4 a_position;
in vec3 a_normal;
in vec4 a_color;

// Scene uniforms
uniform vec3 u_lightWorldPosition;
uniform vec3 u_viewWorldPosition;

// Model uniforms
uniform mat4 u_world;
uniform mat4 u_worldInverseTransform;
uniform mat4 u_worldViewProjection;

// Transformed normals
out vec3 v_normal;
out vec3 v_surfaceToLight;
out vec3 v_surfaceToView;
// Color of the vertex and position of the surface in the world
out vec4 v_color;
out vec3 v_surfaceWorldPosition;

void main() {
    // Transform the position of the vertices
    gl_Position = u_worldViewProjection * a_position;

    // Transform the normal vector along with the object
    v_normal = mat3(u_worldInverseTransform) * a_normal;

    // Get world position of the surface
    vec3 surfaceWorldPosition = (u_world * a_position).xyz;

    // Direction from the surface to the light
    v_surfaceToLight = u_lightWorldPosition - surfaceWorldPosition;

    // Direction from the surface to the view
    v_surfaceToView = u_viewWorldPosition - surfaceWorldPosition;

    // Pass along the color and the world position
    v_color = a_color;
    v_surfaceWorldPosition = surfaceWorldPosition;
}
