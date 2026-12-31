using System.ComponentModel;
using OpenNV.Runtime.SharedContent;

namespace OpenNV.Runtime.Tools.SharedContent;

[Description("The three-dimensional scenery of one Tactics mission. Coordinates are metres in the mission, Y up and Z south. " +
    "The province specifies the datum to subtract and the place to add. The original placements remain in the missions module.")]
[SharedDocument("districts.scene")]
internal sealed record DistrictScene(string Mission, bool Outdoors, float[] From, float[] To,
    string[] Ground, string[] Building, DistrictMesh[] Meshes, DistrictMark[] Marks, DistrictGroup[] Groups, DistrictCarving[] Carvings, SharedScene Scene);

[Description("Shared solid surface reconstructed from directional artwork. Turns identify the measured views. " +
    "Coverage is the projected silhouette intersection divided by the union for each view. " +
    "Places are local-to-mission transforms. Solid has one byte per placement.")]
internal sealed record DistrictCarving(string Source, int[] Turns, float[] Coverage, int Picture, SharedArray Points,
    SharedArray Normals, SharedArray Uvs, SharedArray Order, SharedArray Places, SharedArray Solid);

[Description("Clockwise triangles including the runtime seams and bevels. The land has linear colours and sixteen material weights. " +
    "Ground also has a byte per triangle marking the faces which close a cliff below its walkable surface. " +
    "For buildings and ceilings the two material components are the material index and exposure, and the guide colours are sRGB. " +
    "For luminous geometry the three colour components are sRGB and the fourth is intensity.")]
internal sealed record DistrictMesh(string Kind, bool Solid, SharedArray Points, SharedArray Normals, SharedArray Order,
    SharedArray Colours, SharedArray? Materials = null, SharedArray? Cliffs = null);

[Description("One original wall marking clipped on the real receiving triangles. The coordinates refer to the cropped picture.")]
internal sealed record DistrictMark(int Picture, SharedArray Points, SharedArray Normals, SharedArray Uvs);

[Description("A standing model after fitting it to the tile and settling its foot. Its shape carries all its transforms.")]
internal sealed record DistrictGroup(string Model, int Shape, int Count, bool Solid, bool Plant);
