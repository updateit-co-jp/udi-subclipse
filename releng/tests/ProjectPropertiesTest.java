/* SPDX-License-Identifier: EPL-1.0 */

import java.util.Arrays;
import org.tigris.subversion.subclipse.ui.settings.ProjectProperties;
import org.tigris.subversion.subclipse.ui.util.LinkList;

/** Run after the build, with the UI/Core classes, SVN adapter and Eclipse plugins on the classpath. */
public class ProjectPropertiesTest {
  private static final String URL = "https://example.invalid/issue/";
  private static int checks;

  private static void check(boolean condition, String reason) {
    checks++;
    if (!condition) throw new AssertionError(reason);
  }

  private static void expect(ProjectProperties p, String comment, String... ids) {
    LinkList list = p.getLinkList(comment);
    check(Arrays.equals(ids, list.getTexts()), "Issue column: " + comment);
    check(list.getUrls().length == ids.length, "Unexpected link count: " + comment);
    int offset = 0;
    for (String id : ids) {
      int start = comment.indexOf(id, offset);
      int end = start + id.length();
      check(start >= 0, "Test data");
      check(Arrays.equals(list.getLinkRange(start), new int[] {start, id.length()}), "Range: " + id);
      check((URL + id).equals(list.getLinkAt(end - 1)), "Link: " + id);
      check(!list.isLinkAt(start - 1) && !list.isLinkAt(end), "Separator: " + id);
      offset = end;
    }
  }

  public static void main(String[] args) {
    ProjectProperties p = new ProjectProperties();
    p.setMessage("Issue: %BUGID%");
    p.setUrl(URL + "%BUGID%");
    expect(p, "📚 修正\nIssue: 12,34,56", "12", "34", "56");
    expect(p, "Issue: 456, 789\nテスト", "456", "789");
    expect(p, "Issue: , ,12,12,\tABC-5,  ,\r\nend", "12", "12", "ABC-5");
    expect(p, "Issue: \t,, \nextra");
    expect(p, "Ordinary message");
    expect(p, "Issue: 件 1,件 2", "件 1", "件 2");
    p.setMessage("Issue: [%BUGID%]");
    expect(p, "Issue: [12, 34]  \r\nmore", "12", "34");
    expect(p, "Issue: [56]", "56");
    expect(p, "Issue: [unfinished");
    expect(p, "Issue: [7, 8]\n詳しい説明\nIssue: [123,456]\n", "123", "456");
    expect(p, "例：Issue: [1,2]\n別の説明");
    p.setAppend(false);
    expect(p, "Issue: [123,456]\rIssue: [7,8]", "123", "456");
    p.setAppend(true);
    p.setMessage("%BUGID% 完了");
    expect(p, "📚 説明\r\n" + p.getResolvedMessage("123, 456") + "\r\n", "123", "456");
    expect(p, "説明だけの行");
    expect(p, "8 完了\n本文\n123,456 完了", "123", "456");
    check(p.getIssueLinks("通常コメント").getTexts().length == 0, "Require the issue suffix");
    p.setAppend(false);
    expect(p, "123,456 完了\n説明\n8 完了", "123", "456");
    p.setAppend(true);
    p.setMessage("%BUGID%");
    expect(p, "5,7\ncomment", "5", "7");
    p.setMessage("Issue: %BUGID%");
    LinkList list = p.getLinkList("Issue: 1\nSee https://example.invalid/doc");
    check(Arrays.equals(list.getTexts(), new String[] {"1"}), "Only the issue goes in the column");
    check("https://example.invalid/doc".equals(list.getUrls()[1]), "Retain plain links");
    p.setUrl(null);
    list = p.getLinkList("Issue: 1,2");
    check(Arrays.equals(list.getTexts(), new String[] {"1", "2"}), "IDs without a URL");
    check(list.getUrls().length == 0 && list.getLinkRanges().length == 0, "No target, no link");
    p.setLogregex("Issue: [0-9, ]+\n\\d+");
    p.setUrl(URL + "%BUGID%");
    expect(p, "📚 修正\nIssue: 12,34,56\nunrelated 77", "12", "34", "56");
    expect(p, "Issue: 456, 789\nIssue: 456, 987\nother text", "456", "789", "456", "987");
    p.setLogregex("Issue: [0-9, ]+\r\n(\\d+)");
    expect(p, "Issue: 1, 2", "1", "2");
    p.setLogregex("Issue: [#0-9, ]+\n#(\\d+)");
    expect(p, "Issue: #12, #34", "12", "34");
    p.setLogregex("Issue: (\\d+)(?:,(\\d+))?");
    expect(p, "Issue: 12 and Issue: 34,56", "12", "34", "56");
    p.setLogregex("Issue: (\\d*)");
    expect(p, "Issue: \nIssue: 34", "34");
    p.setLogregex("Issue: \\d+");
    expect(p, "Issue: 77");
    p.setLogregex("Issue: (\\d+)");
    String mixed = "Issue: 12\nhttps://example.invalid/doc";
    check(p.getLinkList(mixed).getUrls().length == 2, "History preserves both URLs");
    check(Arrays.equals(p.getIssueLinks(mixed).getUrls(), new String[] {URL + "12"}), "Bug URL");
    check(p.getIssueLinks("https://example.invalid/doc").getTexts().length == 0, "Plain URL");
    p.setUrl(null);
    check(p.getIssueLinks(mixed).getTexts().length == 1, "Issue without a configured URL");
    check(p.getIssueLinks(mixed).getUrls().length == 0, "No issue URL configured");
    p.setUrl(URL + "%BUGID%");
    for (String invalid : new String[] {"[", "\n", "Issue: (\\d+)\n("}) {
      p.setLogregex(invalid);
      check(p.getIssueLinks(mixed).getTexts().length == 0, "Malformed rule");
      check(p.getLinkList(mixed).getUrls().length == 1, "Plain URL with malformed rule");
    }
    p.setLogregex(null);
    expect(p, "Issue: 1, 2", "1", "2");
    check(p.getLinkList(null).getTexts().length == 0, "Absent message");
    System.out.println("ProjectPropertiesTest: " + checks + " checks passed");
  }
}
