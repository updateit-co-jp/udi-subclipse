/**
 * ***************************************************************************** Copyright (c) 2004,
 * 2006 Subclipse project and others. All rights reserved. This program and the accompanying
 * materials are made available under the terms of the Eclipse Public License v1.0 which accompanies
 * this distribution, and is available at http://www.eclipse.org/legal/epl-v10.html
 *
 * <p>Contributors: Subclipse project committers - initial API and implementation
 * ****************************************************************************
 */
package org.tigris.subversion.subclipse.ui.settings;

import java.io.File;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.regex.PatternSyntaxException;
import org.eclipse.core.resources.IResource;
import org.tigris.subversion.subclipse.core.ISVNLocalResource;
import org.tigris.subversion.subclipse.core.ISVNRemoteResource;
import org.tigris.subversion.subclipse.core.SVNException;
import org.tigris.subversion.subclipse.core.resources.SVNWorkspaceRoot;
import org.tigris.subversion.subclipse.ui.Policy;
import org.tigris.subversion.subclipse.ui.util.LinkList;
import org.tigris.subversion.svnclientadapter.ISVNProperty;
import org.tigris.subversion.svnclientadapter.SVNUrl;

public class ProjectProperties {
  protected String label = "Issue Number:"; // $NON-NLS-1$
  protected String message;
  protected boolean number = false;
  protected String url;
  protected boolean warnIfNoIssue = false;
  protected boolean append = true;
  protected String logregex;

  private static final String URL = "://"; // $NON-NLS-1$

  private static final List<String> propertyFilterList = new ArrayList<String>();

  static {
    propertyFilterList.add("bugtraq:message");
    propertyFilterList.add("bugtraq:label");
    propertyFilterList.add("bugtraq:url");
    propertyFilterList.add("bugtraq:number");
    propertyFilterList.add("bugtraq:warnifnoissue");
    propertyFilterList.add("bugtraq:append");
    propertyFilterList.add("bugtraq:logregex");
  }

  public ProjectProperties() {
    super();
  }

  public boolean isAppend() {
    return append;
  }

  public void setAppend(boolean append) {
    this.append = append;
  }

  public String getLabel() {
    return label;
  }

  public void setLabel(String label) {
    this.label = label;
  }

  public String getMessage() {
    return message;
  }

  public void setMessage(String message) {
    this.message = message;
  }

  public boolean isNumber() {
    return number;
  }

  public void setNumber(boolean number) {
    this.number = number;
  }

  public String getUrl() {
    return url;
  }

  public void setUrl(String url) {
    this.url = url;
  }

  public boolean isWarnIfNoIssue() {
    return warnIfNoIssue;
  }

  public void setWarnIfNoIssue(boolean warnIfNoIssue) {
    this.warnIfNoIssue = warnIfNoIssue;
  }

  public String getLogregex() {
    return logregex;
  }

  public void setLogregex(String logregex) {
    this.logregex = logregex;
  }

  public String getResolvedMessage(String issue) {
    if (message == null || issue == null) return null;
    return message.replace("%BUGID%", issue); // $NON-NLS-1$
  }

  public String getResolvedUrl(String issue) {
    if (url == null || issue == null) return null;
    return url.replace("%BUGID%", issue); // $NON-NLS-1$
  }

  // The history text also links ordinary URLs. Bug actions must see issue links only.
  public LinkList getLinkList(String commitMessage) {
    return collectLinks(commitMessage, true);
  }

  public LinkList getIssueLinks(String commitMessage) {
    return collectLinks(commitMessage, false);
  }

  private LinkList collectLinks(String commitMessage, boolean includeUrls) {
    IssueLinks result = new IssueLinks();
    if (commitMessage != null && !commitMessage.isEmpty()) {
      String expression = logregex;
      if (expression != null) {
        Rule rule = currentRule(expression);
        if (rule.filter != null) {
          Matcher filter = rule.filter.matcher(commitMessage);
          while (filter.find()) {
            if (rule.ids == null) {
              result.addGroups(filter, 0, 1);
            } else {
              Matcher ids = rule.ids.matcher(filter.group());
              // Keep existing capture-based settings; a bare second expression also identifies IDs.
              int firstGroup = ids.groupCount() == 0 ? 0 : 1;
              while (ids.find()) result.addGroups(ids, filter.start(), firstGroup);
            }
          }
        }
      } else if (message != null) {
        addTemplateIssues(commitMessage, result);
      }
      if (includeUrls) result.include(getUrls(commitMessage));
    }
    return result.toLinkList();
  }

  // A history table can parse the same project setting for every row and every sort comparison.
  private volatile Rule cachedRule;

  private Rule currentRule(String expression) {
    Rule rule = cachedRule;
    if (rule == null || !rule.expression.equals(expression)) {
      rule = Rule.parse(expression);
      cachedRule = rule;
    }
    return rule;
  }

  private record Rule(String expression, Pattern filter, Pattern ids) {
    static Rule parse(String expression) {
      String[] lines = expression.split("\\r\\n|[\\r\\n]", 3);
      if (!lines[0].isBlank()) {
        try {
          Pattern filter = Pattern.compile(lines[0].trim());
          Pattern ids =
              lines.length < 2 || lines[1].isBlank() ? null : Pattern.compile(lines[1].trim());
          return new Rule(expression, filter, ids);
        } catch (PatternSyntaxException e) {
          // A bad property must not prevent reading the log or suppress missing-issue warnings.
        }
      }
      return new Rule(expression, null, null);
    }
  }

  private final class IssueLinks {
    private final List<int[]> ranges = new ArrayList<>();
    private final List<String> urls = new ArrayList<>();
    private final List<String> texts = new ArrayList<>();

    void addGroups(Matcher match, int offset, int firstGroup) {
      for (int i = firstGroup; i <= match.groupCount(); i++) {
        if (match.start(i) >= 0 && match.end(i) > match.start(i)) {
          add(match.group(i), offset + match.start(i));
        }
      }
    }

    void add(String id, int start) {
      if (id.isBlank()) return;
      texts.add(id);
      String target = getResolvedUrl(id);
      if (target != null && !target.isBlank()) {
        ranges.add(new int[] {start, id.length()});
        urls.add(target);
      }
    }

    void include(LinkList other) {
      Collections.addAll(ranges, other.getLinkRanges());
      Collections.addAll(urls, other.getUrls());
    }

    LinkList toLinkList() {
      return new LinkList(
          ranges.toArray(int[][]::new), urls.toArray(String[]::new), texts.toArray(String[]::new));
    }
  }

  private void addTemplateIssues(String commitMessage, IssueLinks result) {
    String bugID = "%BUGID%"; // $NON-NLS-1$
    int marker = message.indexOf(bugID);
    if (marker == -1) return;
    String prefix = message.substring(0, marker);
    String suffix = message.substring(marker + bugID.length()).stripTrailing();

    // The issue field emits a separate line. A quoted example in the body must not
    // hide that line. With just %BUGID% we cannot tell it apart from ordinary text;
    // preserve the historical first-line behavior in that case.
    int start = -1;
    int end = -1;
    for (int line = 0; line < commitMessage.length(); ) {
      int next = line;
      while (next < commitMessage.length()
          && commitMessage.charAt(next) != '\n'
          && commitMessage.charAt(next) != '\r') next++;
      if (commitMessage.startsWith(prefix, line)) {
        int first = line + prefix.length();
        int limit = next;
        while (limit > first && Character.isWhitespace(commitMessage.charAt(limit - 1))) limit--;
        int last = limit - suffix.length();
        if (first <= last && commitMessage.startsWith(suffix, last)) {
          start = first;
          end = last;
          if (!append || (prefix.isEmpty() && suffix.isEmpty())) break;
        }
      }
      line = next + 1;
    }
    if (start < 0) return;

    // Use offsets in the original comment: trimming or splitting a copy loses link positions.
    for (int pos = start; pos <= end; pos++) {
      if (pos < end && commitMessage.charAt(pos) != ',') continue;
      int limit = pos;
      while (start < limit && Character.isWhitespace(commitMessage.charAt(start))) start++;
      while (limit > start && Character.isWhitespace(commitMessage.charAt(limit - 1))) limit--;
      if (start < limit) result.add(commitMessage.substring(start, limit), start);
      start = pos + 1;
    }
  }

  public static LinkList getUrls(String s) {
    int max = 0;
    int i = -1;
    if (s != null) {
      max = s.length();
      i = s.indexOf(URL);
    }
    ArrayList linkRanges = new ArrayList();
    ArrayList links = new ArrayList();
    while (i != -1) {
      while (i != -1) {
        if (Character.isWhitespace(s.charAt(i))
            || s.substring(i, i + 1).equals("\n")) { // $NON-NLS-1$
          i++;
          break;
        }
        i--;
      }
      int start = (i < 0) ? 0 : i;
      // look for the first whitespace character
      boolean found = false;
      i += URL.length();
      while (!found && i < max) {
        found =
            (Character.isWhitespace(s.charAt(i))
                || s.substring(i, i + 1).equals("\n")); // $NON-NLS-1$
        i++;
      }
      if (i != max) i--;
      linkRanges.add(new int[] {start, i - start});
      links.add(s.substring(start, i));
      i = s.indexOf(URL, i);
    }
    return new LinkList(
        (int[][]) linkRanges.toArray(new int[linkRanges.size()][2]),
        (String[]) links.toArray(new String[links.size()]),
        null);
  }

  // Return error message if there are any problems with the issue that was entered.
  public String validateIssue(String issue) {
    if (number) {
      if (!hasOnlyDigits(issue)) return Policy.bind("CommitDialog.number", label); // $NON-NLS-1$
    }
    return null;
  }

  // Helper method to test for all numerics and commas.
  private boolean hasOnlyDigits(String s) {
    for (int i = 0; i < s.length(); i++)
      if ((!(s.charAt(i) == ',')) && !Character.isDigit(s.charAt(i))) return false;
    return true;
  }

  public String toString() {
    return "bugtraq:label: "
        + label
        + "\n"
        + //$NON-NLS-1$ //$NON-NLS-2$
        "bugtraq:logregex: "
        + logregex
        + "\n"
        + //$NON-NLS-1$ //$NON-NLS-2$
        "bugtraq:message: "
        + message
        + "\n"
        + //$NON-NLS-1$ //$NON-NLS-2$
        "bugtraq:number: "
        + number
        + "\n"
        + //$NON-NLS-1$ //$NON-NLS-2$
        "bugtraq:url: "
        + url
        + "\n"
        + //$NON-NLS-1$ //$NON-NLS-2$
        "bugtraq:warnifnoissue: "
        + warnIfNoIssue
        + "\n"
        + //$NON-NLS-1$ //$NON-NLS-2$
        "bugtraq:append: "
        + append; //$NON-NLS-1$
  }

  private static ProjectProperties getProjectProperties(File file, ISVNLocalResource svnResource)
      throws SVNException {
    if (file == null) return null;

    ISVNLocalResource parent = svnResource;
    while (parent != null) {
      if (parent.exists() && parent.isManaged() && !parent.getStatusFromCache().isDeleted()) {
        break;
      }
      parent = parent.getParent();
    }
    if (parent == null
        || !parent.exists()
        || !parent.isManaged()
        || parent.getStatusFromCache().isDeleted()) {
      return null;
    }

    String message = null;
    String logregex = null;
    String label = null;
    String url = null;
    boolean number = false;
    boolean warnifnoissue = false;
    boolean append = true;
    ISVNProperty[] bugtraqProperties =
        parent.getPropertiesIncludingInherited(false, true, propertyFilterList);
    for (ISVNProperty prop : bugtraqProperties) {
      if (prop.getName().equals("bugtraq:message")) {
        message = prop.getValue();
      } else if (prop.getName().equals("bugtraq:logregex")) {
        logregex = prop.getValue();
      } else if (prop.getName().equals("bugtraq:label")) {
        label = prop.getValue();
      } else if (prop.getName().equals("bugtraq:url")) {
        url = resolveUrl(prop.getValue(), svnResource);
      } else if (prop.getName().equals("bugtraq:number")) {
        number = prop.getValue().equalsIgnoreCase("true");
      } else if (prop.getName().equals("bugtraq:warnifnoissue")) {
        warnifnoissue = prop.getValue().equalsIgnoreCase("true");
      } else if (prop.getName().equals("bugtraq:append")) {
        append = prop.getValue().equalsIgnoreCase("true");
      }
    }
    ProjectProperties projectProperties = null;
    if (message != null || logregex != null) {
      projectProperties = new ProjectProperties();
      projectProperties.setMessage(message);
      projectProperties.setLogregex(logregex);
      if (label != null) {
        projectProperties.setLabel(label);
      }
      projectProperties.setUrl(url);
      projectProperties.setNumber(number);
      projectProperties.setWarnIfNoIssue(warnifnoissue);
      projectProperties.setAppend(append);
    }
    return projectProperties;
  }

  // Get ProjectProperties for selected resource.
  public static ProjectProperties getProjectProperties(IResource resource) throws SVNException {
    if (resource == null || resource.getLocation() == null) return null;
    ISVNLocalResource svnResource = SVNWorkspaceRoot.getSVNResourceFor(resource);
    if (svnResource != null) {
      return getProjectProperties(new File(resource.getLocation().toString()), svnResource);
    }
    return null;
  }

  private static String resolveUrl(String url, ISVNLocalResource svnResource) {
    String resolvedUrl = null;

    // Relative to repository root, with navigators.
    if (url.startsWith("^/")) {
      SVNUrl repositoryUrl = svnResource.getRepository().getUrl();
      String path = url.substring(1);
      while (path.startsWith("/..")) {
        if (repositoryUrl.getParent() == null) break;
        repositoryUrl = repositoryUrl.getParent();
        path = path.substring(3);
      }
      resolvedUrl = repositoryUrl + path;
    }

    // Relative to host.
    else if (url.startsWith("/")) {
      String resourceUrl = svnResource.getUrl().toString();
      String protocol = svnResource.getUrl().getProtocol();
      int start = protocol.length();
      while (resourceUrl.substring(start, start + 1).equals(":")
          || resourceUrl.substring(start, start + 1).equals("/")) start++;
      int end = resourceUrl.indexOf("/", start);
      if (end == -1) resolvedUrl = resourceUrl + url;
      else resolvedUrl = resourceUrl.substring(0, end) + url;
    }

    //  Non-relative
    else resolvedUrl = url;

    return resolvedUrl;
  }

  public static ProjectProperties getProjectProperties(ISVNRemoteResource remoteResource)
      throws SVNException {
    return getProjectProperties(remoteResource.getResource());
  }
}
