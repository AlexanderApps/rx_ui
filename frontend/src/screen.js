// Which frame and layout fit the screen (spec: phones < 768px use the mobile frame;
// the desktop frame from 768px, with list and document side by side from 1280px).
import { breakpointsTailwind, useBreakpoints } from "@vueuse/core";

const bp = useBreakpoints(breakpointsTailwind);
export const isMobile = bp.smaller("md"); // < 768
export const isWide = bp.greaterOrEqual("xl"); // >= 1280
