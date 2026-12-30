# Contributing

Thanks for helping! Pull requests are welcome.

## Contributor agreement (MIT)

This project is released under the [MIT License](LICENSE). By signing this agreement you
confirm for all your contributions to this project that:

1. You wrote the contribution yourself, or you have the right to submit it.
2. Your contribution is licensed to the project and to everyone who receives it
   under the MIT License (same terms as `LICENSE`), and you grant the maintainer
   the right to release it under the MIT License.
3. You keep the copyright to your contribution.

**You sign once per author, not per pull request.** On your first pull request the CLA bot
comments with instructions: reply with exactly

> I have read the CLA Document and I hereby sign the CLA

Your GitHub username is then recorded in the `cla-signatures` branch (`signatures/cla.json`)
and all your later pull requests pass the `CLAAssistant` check automatically. Comment
`recheck` to re-run the check. The maintainer and bots (Dependabot) are exempt.

## AI use policy

Use whatever tools you like, including AI assistants. You remain the author: review and
understand what you submit, and make sure you can sign the contributor agreement for it.

Every pull request description must state clearly and completely:

* which AI tools you used (ideally also the model and provider), and
* what you used them for.

This is about significant parts of a pull request being generated or reworked by AI, in
code or documentation. Code completion (even AI powered) and spell checking do not count.
If you used no AI, say so or write "none".

Modelled on the
[AI policy for pull requests of Opencast](https://docs.opencast.org/develop/developer/participate/development-process/).

## Development

* Pure logic lives in `custom_components/stundenplan/schedule.py` and is covered by
  `python -m pytest tests`.
* CI runs the tests, Hassfest and the HACS validation on every pull request.
