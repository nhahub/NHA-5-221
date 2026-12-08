import { feature } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import usAtlas from "us-atlas/states-albers-10m.json";
import { fipsToAbbreviation, geometryToPath } from "./choropleth";
import type { PathGeometry } from "./choropleth";

export interface StateShape {
  abbreviation: string;
  name: string;
  path: string;
}

export const MAP_WIDTH = 975;
export const MAP_HEIGHT = 610;

function buildShapes(): StateShape[] {
  const topology = usAtlas as unknown as Topology;
  const states = topology.objects.states as GeometryCollection;
  const collection = feature(topology, states);
  const features = "features" in collection ? collection.features : [collection];
  const shapes: StateShape[] = [];
  for (const item of features) {
    const abbreviation = fipsToAbbreviation(item.id);
    if (abbreviation === null || item.geometry === null) {
      continue;
    }
    const properties = (item.properties ?? {}) as { name?: string };
    shapes.push({
      abbreviation,
      name: properties.name ?? abbreviation,
      path: geometryToPath(item.geometry as unknown as PathGeometry),
    });
  }
  return shapes;
}

export const STATE_SHAPES: StateShape[] = buildShapes();
