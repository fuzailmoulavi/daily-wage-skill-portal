import {
  BrickWall,
  Droplet,
  Grid2x2,
  Hammer,
  HandHelping,
  HardHat,
  Package,
  PaintRoller,
  Ruler,
  Settings,
  Sparkles,
  Sprout,
  Trees,
  Truck,
  Wrench,
  Zap,
} from "lucide-react";

const ICON_MAP = {
  "hard-hat": HardHat,
  wrench: Wrench,
  truck: Truck,
  "brick-wall": BrickWall,
  hammer: Hammer,
  "paint-roller": PaintRoller,
  ruler: Ruler,
  grid: Grid2x2,
  zap: Zap,
  droplet: Droplet,
  sparkles: Sparkles,
  settings: Settings,
  sprout: Sprout,
  package: Package,
  "hand-helping": HandHelping,
  trees: Trees,
};

/**
 * Renders a crisp Lucide icon for any skill or sector taxonomy icon_key.
 */
export function SkillIcon({ iconKey, size = 18, className = "" }) {
  const IconComponent = ICON_MAP[iconKey] || Wrench;
  return <IconComponent size={size} className={className} aria-hidden="true" />;
}
