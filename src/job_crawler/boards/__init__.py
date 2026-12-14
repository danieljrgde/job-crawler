from typing import Annotated

from pydantic import Field

from job_crawler.boards.ashby import Ashby as Ashby
from job_crawler.boards.greenhouse import Greenhouse as Greenhouse
from job_crawler.boards.lever import Lever as Lever
from job_crawler.boards.smartrecruiters import SmartRecruiters as SmartRecruiters
from job_crawler.boards.workable import Workable as Workable
from job_crawler.boards.workday import Workday as Workday

# Registry of supported boards: the ``ats`` key of a company's ``[board]``
# table picks the class. Add new boards to this union.
AnyBoard = Annotated[Ashby | Greenhouse | Lever | SmartRecruiters | Workable | Workday, Field(discriminator="ats")]
