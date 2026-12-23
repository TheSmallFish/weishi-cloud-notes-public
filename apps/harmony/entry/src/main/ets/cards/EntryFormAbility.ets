import { Want } from '@kit.AbilityKit';
import { FormExtensionAbility, formBindingData, formInfo } from '@kit.FormKit';
import { binding, refreshCard, trackCard } from './CardStore';

export default class EntryFormAbility extends FormExtensionAbility {
  onAddForm(want: Want): formBindingData.FormBindingData {
    const id = want.parameters?.[formInfo.FormParam.IDENTITY_KEY] as string;
    const dimension = want.parameters?.[formInfo.FormParam.DIMENSION_KEY] as number;
    trackCard(this.context, id, dimension === formInfo.FormDimension.Dimension_2_4);
    return binding(this.context, id);
  }

  onUpdateForm(formId: string): void {
    refreshCard(this.context, formId);
  }

  onRemoveForm(formId: string): void {
    trackCard(this.context, formId);
  }
}
