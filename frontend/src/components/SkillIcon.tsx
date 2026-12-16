import {
  BrickWall,
  Compass,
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
  compass: Compass,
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

interface Props {
  iconKey: string;
  size?: number;
  className?: string;
}

export function SkillIcon({ iconKey, size = 18, className = "" }: Props) {
  const IconComponent =
    ICON_MAP[iconKey as keyof typeof ICON_MAP] || Wrench;
  return <IconComponent size={size} className={className} aria-hidden="true" />;
}
