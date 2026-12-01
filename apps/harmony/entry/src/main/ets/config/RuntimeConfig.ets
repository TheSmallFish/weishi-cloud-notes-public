import { url, util } from '@kit.ArkTS';
import { resourceManager } from '@kit.LocalizationKit';

const RUNTIME_CONFIG_FILE: string = 'weishi-runtime.json';

interface RuntimeConfig {
  apiOrigin?: string;
}

export function normalizeApiOrigin(address: string): string | undefined {
  try {
    const parsed = url.URL.parseURL(address.trim());
    if ((parsed.protocol !== 'http:' && parsed.protocol !== 'https:') ||
      !parsed.hostname || parsed.username || parsed.password || parsed.pathname !== '/' ||
      parsed.search || parsed.hash) {
      return undefined;
    }
    return parsed.origin;
  } catch {
    return undefined;
  }
}

export function readApiOrigin(resources: resourceManager.ResourceManager): string {
  try {
    const bytes = resources.getRawFileContentSync(RUNTIME_CONFIG_FILE);
    const config = JSON.parse(util.TextDecoder.create('utf-8').decodeToString(bytes)) as RuntimeConfig;
    return typeof config.apiOrigin === 'string' ? normalizeApiOrigin(config.apiOrigin) ?? '' : '';
  } catch {
    return '';
  }
}
