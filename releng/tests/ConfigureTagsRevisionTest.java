/*******************************************************************************
 * This program and the accompanying materials are made available under the
 * terms of the Eclipse Public License v1.0 which accompanies this distribution,
 * and is available at https://www.eclipse.org/legal/epl-v10.html
 *******************************************************************************/
package org.tigris.subversion.subclipse.ui.wizards.dialogs;

import java.lang.reflect.Field;
import java.util.Arrays;
import org.eclipse.jface.dialogs.IDialogConstants;
import org.eclipse.jface.viewers.StructuredSelection;
import org.eclipse.jface.viewers.TreeViewer;
import org.eclipse.swt.SWT;
import org.eclipse.swt.widgets.Button;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Event;
import org.eclipse.swt.widgets.Shell;
import org.eclipse.swt.widgets.Text;
import org.tigris.subversion.subclipse.core.ISVNLocalResource;
import org.tigris.subversion.subclipse.core.history.Alias;
import org.tigris.subversion.subclipse.core.history.AliasManager;
import org.tigris.subversion.subclipse.core.history.Tags;

/** Run on the Eclipse UI thread with a disposable JavaHL WC containing exactly FIXTURE. */
public final class ConfigureTagsRevisionTest {
  public static final String FIXTURE = "7,withoutPath\n8,withPath,/tags/b,tag";

  public static void verify(Shell shell, ISVNLocalResource target) throws Exception {
    if (!FIXTURE.equals(target.getSvnProperty("subclipse:tags").getValue())) {
      throw new IllegalArgumentException("Expected disposable tag fixture");
    }
    var page = new SvnWizardConfigureTagsPage(new ISVNLocalResource[] {target});
    var dialog = new SvnWizardDialog(shell, new SvnWizard(page));
    dialog.create();
    dialog.getShell().open();
    try {
      var tree = (TreeViewer) field(page, "treeViewer");
      var revision = (Text) field(page, "revisionText");
      var apply = (Button) field(page, "applyButton");
      var finish = button(dialog.getShell(), IDialogConstants.FINISH_ID);
      var aliases = ((Tags) field(page, "tags")).getTags();
      Alias tag = Arrays.stream(aliases).filter(a -> a.getName().equals("withoutPath")).findFirst().get();
      var labels = (org.eclipse.jface.viewers.ILabelProvider) tree.getLabelProvider();
      var image = labels.getImage(tag);
      check(image != null && !image.isDisposed() && labels.getImage(tag) == image, "reuse tag image");
      tree.expandAll();
      tree.setSelection(new StructuredSelection(tag), true);
      check(!apply.isEnabled() && !(boolean) field(page, "tagUpdatePending"), "unchanged row");
      for (String input : new String[] {"", "HEAD", "-1", "0", "1.5", "2147483648"}) {
        revision.setText(input);
        check(!apply.isEnabled() && !finish.isEnabled() && !page.performFinish(), "invalid: " + input);
        check(tag.getRevision() == 7, "original revision");
      }
      revision.setText("9");
      check(apply.isEnabled() && finish.isEnabled() && page.getErrorMessage() == null, "valid edit");
      apply.notifyListeners(SWT.Selection, new Event());
      tree.setSelection(new StructuredSelection(aliases), true);
      check(!apply.isEnabled() && finish.isEnabled(), "multiple selected");
      tree.setSelection(StructuredSelection.EMPTY, true);
      check(!apply.isEnabled() && finish.isEnabled(), "nothing selected");
      dialog.finishPressed();
      var saved = new AliasManager(target.getResource(), false).getTags();
      check(saved.length == 2, "number of rows");
      check(Arrays.stream(saved).anyMatch(a -> "withoutPath".equals(a.getName())
          && a.getRevision() == 9 && "".equals(a.getRelativePath()) && !a.isBranch()), "pathless tag");
      check(Arrays.stream(saved).anyMatch(a -> "withPath".equals(a.getName())
          && a.getRevision() == 8 && "/tags/b".equals(a.getRelativePath()) && !a.isBranch()), "other row");
    } finally {
      if (dialog.getShell() != null && !dialog.getShell().isDisposed()) dialog.close();
    }
  }

  private static Object field(Object object, String name) throws ReflectiveOperationException {
    Field field = object.getClass().getDeclaredField(name);
    field.setAccessible(true);
    return field.get(object);
  }

  private static Button button(Composite parent, int id) {
    for (var control : parent.getChildren()) {
      if (control instanceof Button button && Integer.valueOf(id).equals(button.getData())) return button;
      if (control instanceof Composite child) {
        Button result = button(child, id);
        if (result != null) return result;
      }
    }
    return null;
  }

  private static void check(boolean valid, String label) {
    if (!valid) throw new AssertionError(label);
  }
}
